// Adapter for the live, unmodified TypeR Studio 0.1.11 renderer.
// Inputs are data. The Python bridge transfers them separately from this program.
(() => {
  const P = window.TypeRPhotoshop, A = window.TypeRApp, M = window.TypeRTextMask;
  const O = P.ops, H = P.host, fonts = window.TypeRFonts;
  const ensure = (value, why) => { if (!value) throw new Error(why); };
  const documents = [], records = new Map();
  let parts = [], transfer, current, detection;
  const file = name => new File(parts.splice(0), name);
  const getLayer = (doc, id) => doc.state.layers.find(l => l.id === id);
  const center = ([l,t,r,b]) => [(l+r)/2,(t+b)/2];
  const norm = str => str.replace(/\s+/gu, " ").trim();
  const areaBox = a => [a.left,a.top,a.left+a.width,a.top+a.height];
  const intersects = ([l,t,r,b],[x,y,u,v]) => Math.min(r,u)>Math.max(l,x) && Math.min(b,v)>Math.max(t,y);

  function analyzeBody(doc, region) {
    // Probe inside the contour but away from the detected lettering.
    const [l,t,r,b] = region.body;
    const [u,v,x,y] = region.text;
    const [cx,cy] = center(region.body);
    const seeds = [[(l+u)/2,cy],[(x+r)/2,cy],[cx,(v+t)/2],[cx,(y+b)/2]];
    for (const [sx,sy] of seeds) {
      const px = Math.floor(sx), py = Math.floor(sy);
      const a = P.bubbleBodyAt(doc,px,py);
      if (!a || !a.body) continue;
      const [left,top,right,bottom] = areaBox(a);
      if (left>u || top>v || right<x || bottom<y) continue;
      if (a.width*a.height > (r-l)*(b-t)*(region.group ? 4 : 1.6)) continue;
      // A connected pair can share a single native mask. Keep the detected lobe.
      const bounds = region.group ? [Math.max(left,l),Math.max(top,t),Math.min(right,r),Math.min(bottom,b)] : areaBox(a);
      return {bounds,seed:[px,py],native:areaBox(a)};
    }
    throw new Error("No native bubble body enclosing the Korean text");
  }

  function masks(doc, work) {
    const {width:w,height:h} = doc;
    const pixels = P.pagePixels(doc);
    const used = new Set();
    for (const item of work) {
      const [l,t,r,b] = item.region.text;
      const selected = detection.areas.filter(a => intersects(areaBox(a),item.region.text));
      if (selected.length) {
        for (const a of selected) {
          ensure(!used.has(a),"A native mask overlaps multiple translations");
          used.add(a);
        }
      }
      const mask = new Uint8Array(w*h);
      if (selected.length) {
        for (const a of selected) {
          for (let row=0;row<a.height;row++) {
            const start=row*a.width;
            mask.set(a.data.subarray(start,start+a.width),(a.top+row)*w+a.left);
          }
        }
      } else {
        // Detection assistance only. TypeR classifies and paints the area.
        for (let row=t;row<b;row++) mask.fill(1,row*w+l,row*w+r);
      }
      const grown = M.dilate(mask,w,h,Math.max(2,Math.round(Math.min(r-l,b-t)*0.10)));
      const pieces = M.areasOf(grown,pixels,w,h,Math.max(4,Math.round((b-t)*.15)));
      ensure(pieces.length,"Native text mask is empty");
      for (const a of pieces) {
        const [x1,y1,x2,y2] = areaBox(a);
        const [left,top,right,bottom] = item.body.bounds;
        ensure(x1>left && y1>top && x2<right && y2<bottom,"Mask approaches a bubble boundary");
      }
      item.source = selected.length ? "TypeRTextMask.detect" : "local OCR";
      item.pieces = pieces;
    }
    if (detection.areas.some(a=>!used.has(a) && work.some(i=>intersects(areaBox(a),i.body.bounds)))) {
      throw new Error("Additional unmatched text inside a proposed body");
    }
  }

  async function clean(doc, work) {
    const plain = [];
    for (const item of work) {
      for (const piece of item.pieces) {
        if (piece.plain) {
          plain.push(piece);
          continue;
        }
        O.chooseLayers([doc.state.layers[0].id]);
        O.selectMask(piece.data,piece.width,piece.height,piece.left,piece.top,"Korean text");
        const result = await O.contentAwareFill({output:"new"},()=>{});
        ensure(result==="done","TypeR content-aware fill failed");
        O.deselect();
      }
    }
    if (plain.length) {
      const status=O.fillPlain(doc,plain,"TypeR Clean");
      ensure(status && !status.hidden,"Native clean layer unavailable");
    }
    // Reject unremoved pixels inside flat fills before English can cover them.
    const pixels=P.pagePixels(doc);
    for (const a of plain) {
      for (let i=0;i<a.data.length;i++) {
        if (!a.data[i]) continue;
        const p=4*((a.top+Math.floor(i/a.width))*doc.width+a.left+i%a.width);
        ensure(Math.abs(pixels[p]-a.colour.r)<=1 && Math.abs(pixels[p+1]-a.colour.g)<=1 &&
               Math.abs(pixels[p+2]-a.colour.b)<=1,"Residual pixels inside native plain mask");
      }
    }
  }

  async function paste(doc,item,frameWidth) {
    const {entry,body,region} = item;
    const [x,y] = center(body.bounds);
    const [l,,r] = body.bounds;
    const [sx,sy] = body.seed;
    O.wandAt(sx,sy,"replace",false);
    const capture=JSON.parse(H.smartPasteCapture({trigger:{source:"manual",lastSource:"wand",lastClick:{x:sx,y:sy}}}));
    ensure(capture.documentId===doc.id && capture.selectionBounds,"Smart Paste capture failed");
    const style = {...P.app.textDefaults};
    const face = fonts.get(style.font);
    ensure(face?.ready && !fonts.isMissing(style.font),"Missing TypeR default font "+style.font);
    const params=P.paramsFromStyle(style,entry.text,null,style.size);
    const lt=params.layerText;
    const colour=item.pieces[0].colour;
    if (colour && (colour.r*.299+colour.g*.587+colour.b*.114)<128) {
      lt.textStyleRange[0].textStyle.color={red:255,green:255,blue:255};
    }
    lt.textClickPoint={horizontal:0,vertical:0};
    lt.textShape=[{textType:"box",orientation:"horizontal",box:{
      width:(r-l)*frameWidth,height:1,autoHeight:true,verticalAlign:"center"}}];
    const original=P.newTextLayer(doc,params,null,entry.text);
    const layer=P.centredOn(original,doc,x,y);
    const session={plan:{autoClean:false},text:{params:layer.params},layerName:entry.text};
    const result=JSON.parse(H.smartPasteCommit({documentId:doc.id,sessions:[session]}));
    ensure(result.layerIds?.length===1,"Smart Paste did not create exactly one layer");
    item.id=result.layerIds[0];
    item.originalSize=style.size;
    item.font=style.font;
    ensure(getLayer(doc,item.id)?.kind==="text","Smart Paste returned an invalid layer");
    O.deselect();
  }

  function verify(doc,item) {
    const layer=getLayer(doc,item.id), text=layer.params.layerText;
    const layout=P.layoutLayer(layer,doc), box=P.boxOf(layer,doc);
    const style=text.textStyleRange[0].textStyle;
    const [l,t,r,b]=item.body.bounds;
    const [cx,cy]=center(item.body.bounds);
    ensure(!layout.overflow && box.left>l && box.top>t && box.right<r && box.bottom<b,
           "Text exceeds native body for entry "+item.entry.index);
    ensure(norm(text.textKey)===norm(item.entry.text),"Native reflow changed the wording");
    ensure(style.fontPostScriptName===item.font && fonts.get(item.font)?.ready,"Unexpected font");
    ensure(Math.abs(box.xMid-cx)<1 && Math.abs(box.yMid-cy)<1,"Native centering check failed");
    return {entry:item.entry.index,layer:item.id,body:item.body,maskSource:item.source,
      masks:item.pieces.map(a=>({box:areaBox(a),mode:a.plain?"fillPlain":"contentAwareFill"})),
      font:item.font,initialSize:item.originalSize,size:style.size,box,
      lines:layout.lines.map(line=>line.runs.map(run=>run.text).join(""))};
  }

  window.typerJob={
    resetInput(){parts=[];},
    append(data){parts.push(Uint8Array.from(atob(data),c=>c.charCodeAt(0)));},
    async font(name){await fonts.addFiles([file(name)]);},
    async open(name){
      const f=file(name);
      await O.openBlob(f,name);
      current=P.app.doc;
      ensure(current && current.name===name && !documents.includes(current),"Could not open page");
      documents.push(current);
      detection={areas:[],count:null,seconds:null};
      return [current.width,current.height];
    },
    async detect(timeout){
      const doc=current;
      const result=await M.detect({width:doc.width,height:doc.height,data:P.pagePixels(doc)},
        {signal:AbortSignal.timeout(timeout)});
      ensure(result.mask?.length===doc.width*doc.height,"Invalid native detector response");
      const areas=M.areasOf(result.mask,P.pagePixels(doc),doc.width,doc.height,10);
      detection={areas,count:result.count,seconds:result.seconds};
      return {count:result.count,seconds:result.seconds,areas:areas.map(areaBox)};
    },
    async edit(tasks,frameWidth){
      const doc=current;
      const work=tasks.map(item=>({...item,body:analyzeBody(doc,item.region)}));
      masks(doc,work);
      await clean(doc,work);
      for (const item of work) await paste(doc,item,frameWidth);
      records.set(doc,work);
      ensure(new Set(work.map(i=>i.id)).size===tasks.length,"Duplicate layer ids");
      return work.length;
    },
    async harmonize(){
      const result=await window.TypeRHarmonize.run(documents,{rules:{refit:true}});
      const pages=[];
      for(const doc of documents){
        await A.switchDoc(doc);
        ensure(P.app.doc===doc,"Document switch failed");
        const work=records.get(doc);
        const layers=doc.state.layers.slice();
        for (const item of work) {
          const pos=layers.findIndex(l=>l.id===item.id);
          ensure(pos>=0,"Harmonization lost a layer");
          layers[pos]=P.centredOn(layers[pos],doc,...center(item.body.bounds));
        }
        O.setLayers(layers,"Center individual bubble bodies");
        pages.push(work.map(i=>verify(doc,i)));
      }
      const {texts,resized,smaller,tight,read,unread,fonts:faces}=result;
      return {pages,harmonization:{texts,resized,smaller,tight,read,unread,fonts:faces}};
    },
    async select(index){
      current=documents[index];
      await A.switchDoc(current);
      ensure(current===P.app.doc,"Wrong export page");
    },
    async prepare(kind){
      transfer=null;
      if(kind==="psd"){
        transfer=new Blob([await TypeRPSD.write(current)]);
      } else {
        ensure(kind==="png","Unknown format");
        // TypeR writes its own PNG into a job-scoped, origin-private file.
        const picker=window.showSaveFilePicker;
        const root=await navigator.storage.getDirectory();
        const handle=await root.getFileHandle(current.id+".png",{create:true});
        try {
          window.showSaveFilePicker=async()=>handle;
          await A.exportImage("image/png");
          transfer=await handle.getFile();
        } finally {window.showSaveFilePicker=picker;}
      }
      return transfer.size;
    },
    async chunk(start,length){
      const bytes=new Uint8Array(await transfer.slice(start,start+length).arrayBuffer());
      let output="";
      for(let i=0;i<bytes.length;i+=8192)output+=String.fromCharCode(...bytes.subarray(i,i+8192));
      return btoa(output);
    }
  };
  return true;
})()
