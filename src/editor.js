// Adapter for the live, unmodified TypeR Studio 0.1.11 renderer.
// Inputs are data. The Python bridge transfers them separately from this program.
(() => {
  const P = window.TypeRPhotoshop, A = window.TypeRApp, M = window.TypeRTextMask;
  const O = P.ops, H = P.host, fonts = window.TypeRFonts;
  const ensure = (value, why) => { if (!value) throw new Error(why); };
  const documents = [], records = new Map();
  const styles = new Map();
  let settings;
  const times={body:0,mask:0,clean:0,paste:0,generation:0,evaluation:0,center:0,harmony:0};
  let input, transfer, current, detection;
  function file(name, bytes) {
    const f=input.files[0];
    ensure(f && f.size===bytes, "Incomplete local file");
    input=null;
    return new File([f],name);
  }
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
    const fragments=[], attempts=[];
    if(region.textured) seeds.push([(l+u)/2, v], [(l+u)/2,y], [(r+x)/2,v], [(r+x)/2,y]);
    for (const [sx,sy] of seeds) {
      const px = Math.floor(sx), py = Math.floor(sy);
      const a = P.bubbleBodyAt(doc,px,py);
      attempts.push(a?areaBox(a):null);
      if (region.bands && a?.body) return {bounds:region.body,seed:[px,py],native:areaBox(a),restricted:true};
      if (!a || !a.body) continue;
      const [left,top,right,bottom] = areaBox(a);
      if (left>u || top>v || right<x || bottom<y) {
        if (region.category==="rectangle" && Math.abs(top-t)<=3 && Math.abs(bottom-b)<=3) {
          fragments.push({box:areaBox(a),seed:[px,py]});
        }
        continue;
      }
      if (a.width*a.height > (r-l)*(b-t)*(region.group ? 4 : 1.6)) continue;
      // A connected pair can share a single native mask. Keep the detected lobe.
      const bounds = region.group ? [Math.max(left,l),Math.max(top,t),Math.min(right,r),Math.min(bottom,b)] : areaBox(a);
      return {bounds,seed:[px,py],native:areaBox(a)};
    }
    // A gradient can split TypeR's colour-based body into multiple strips.
    // Require both native edges to agree with the detected closed rectangle.
    const first=fragments.find(f=>Math.abs(f.box[0]-l)<=3);
    const last=fragments.find(f=>Math.abs(f.box[2]-r)<=3);
    if (first && last && first!==last) {
      return {bounds:region.body,seed:first.seed,native:fragments.map(f=>f.box),fragmented:true};
    }
    if (["light","dark"].includes(region.evidence) && region.outline?.length>=4) {
      const i=attempts.findIndex(a=>a && a[0]<=u && a[1]<=v && a[2]>=x && a[3]>=y);
      if (i>=0) return {bounds:region.body,seed:seeds[i].map(Math.floor),native:attempts[i],restricted:true};
    }
    if (region.textured && region.evidence==="dark") {
      // Dark gradients fragment the native colour selection. The detected
      // lettering must still lie inside the union of Studio's native bodies.
      const covers=([a,b,c,d])=>attempts.some(box=>box && box[0]<=a && box[1]<=b && box[2]>=c && box[3]>=d);
      if (region.spans?.length && region.spans.every(covers)) {
        return {bounds:region.body,seed:seeds[0].map(Math.floor),native:attempts,fragmented:true};
      }
    }
    if (region.category==="small" && region.evidence==="outlined note") {
      const i=attempts.findIndex(a=>a && a[0]<=u && a[1]<=v && a[2]>=x && a[3]>=y);
      if(i>=0) return {bounds:region.body,seed:seeds[i].map(Math.floor),native:attempts[i],restricted:true};
    }
    if (region.bands) {
      for(const seed of seeds.map(point=>point.map(Math.floor))) {
        const choice=O.wandAt(...seed,"replace",false); O.deselect();
        if(choice?.bounds) return {bounds:region.body,seed,native:areaBox(choice.bounds),restricted:true,wand:true};
      }
    }
    if (region.category==="title") {
      const seed=seeds[0].map(Math.floor);
      const selection=O.wandAt(...seed,"replace",false);
      O.deselect();
      if (selection?.bounds) {
        const [a,b,c,d]=areaBox(selection.bounds);
        if (a<=u && b<=v && c>=x && d>=y) return {bounds:region.body,seed,native:[a,b,c,d],wand:true,restricted:true};
      }
    }
    if (region.category==="rectangle") {
      for (const point of seeds) {
        const seed=point.map(Math.floor);
        const selection=O.wandAt(...seed,"replace",false);
        O.deselect();
        if (!selection?.bounds) continue;
        const bounds=areaBox(selection.bounds);
        attempts.push(bounds);
        if (bounds.every((v,i)=>Math.abs(v-region.body[i])<=3)) {
          return {bounds,seed,native:bounds,wand:true};
        }
      }
    }
    throw new Error("Native body "+JSON.stringify(attempts));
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
      // Native classification samples a surrounding band. Include the link
      // radius plus a halo for dilation and colour sampling on every side.
      const link=Math.max(4,Math.round((b-t)*.15));
      const spans=selected.length ? selected.map(areaBox) : item.region.spans?.length ? item.region.spans : [[l,t,r,b]];
      const halo=link+24;
      const ox=Math.max(0,Math.min(...spans.map(s=>s[0]))-halo);
      const oy=Math.max(0,Math.min(...spans.map(s=>s[1]))-halo);
      const width=Math.min(w,Math.max(...spans.map(s=>s[2]))+halo)-ox;
      const height=Math.min(h,Math.max(...spans.map(s=>s[3]))+halo)-oy;
      const mask = new Uint8Array(width*height);
      if (selected.length) {
        for (const a of selected) {
          for (let row=0;row<a.height;row++) {
            const start=row*a.width;
            mask.set(a.data.subarray(start,start+a.width),(a.top+row-oy)*width+a.left-ox);
          }
        }
      } else {
        // Detection assistance only. TypeR classifies and paints the area.
        for (const [left,top,right,bottom] of spans) {
          for (let row=top;row<bottom;row++) mask.fill(1,(row-oy)*width+left-ox,(row-oy)*width+right-ox);
        }
      }
      const grow=item.region.bands ? (item.appearance?.glow && item.region.category!=="small" ? 17 : 6) : Math.max(2,Math.min(5,Math.round(Math.min(r-l,b-t)*0.10)));
      const grown = M.dilate(mask,width,height,grow);
      const pieces = M.areasOf(grown,rows(pixels,w,ox,oy,width,height),width,height,link);
      for (const a of pieces) { a.left+=ox; a.top+=oy; }
      ensure(pieces.length,"Native text mask is empty");
      for (const a of pieces) {
        const [x1,y1,x2,y2] = areaBox(a);
        const [left,top,right,bottom] = item.body.bounds;
        ensure(x1>left && y1>top && x2<right && y2<bottom,"Mask approaches a bubble boundary");
      }
      item.source = selected.length ? "TypeRTextMask.detect" : item.region.bands ? "local letter bands" : ["dark","light"].includes(item.region.evidence) ? "local balloon geometry" : "local OCR";
      if (item.region.textured) for (const a of pieces) a.plain=false;
      item.pieces = pieces;
    }
    if (detection.areas.some(a=>!used.has(a) && work.some(i=>intersects(areaBox(a),i.body.bounds)))) {
      throw new Error("Additional unmatched text inside a proposed body");
    }
  }

  function rows(data, stride, x, y, w, h) {
    const packed=new Uint8ClampedArray(w*h*4);
    for (let j=0;j<h;j++) {
      const offset=((y+j)*stride+x)*4;
      packed.set(data.subarray(offset,offset+w*4),j*w*4);
    }
    return packed;
  }

  async function inpaint(doc, item, piece) {
    // Pass the original pixels and native mask to TypeR. Restrict candidate
    // patches to nearby background so the editor cannot copy a bubble border.
    const {width:w,height:h,left:x,top:y}=piece;
    const [l,t,r,b]=item.body.bounds;
    const pad=2*Math.min(w,h);
    const left=Math.max(l+3,x-pad),top=Math.max(t+3,y-pad);
    const width=Math.min(r-3,x+w+pad)-left,height=Math.min(b-3,y+h+pad)-top;
    const u=x-left,v=y-top;
    ensure(u>0 && v>0 && u+w<width && v+h<height,"Insufficient native inpaint context");
    const data=rows(P.pagePixels(doc),doc.width,left,top,width,height);
    const mask=new Uint8Array(width*height),source=new Uint8Array(mask.length);
    const margin=Math.max(4,Math.floor(Math.min(w,h)*.6));
    for(let j=0;j<height;j++) {
      const start=j*width;
      source.fill(1,start+Math.max(0,u-margin),start+Math.min(width,u+w+margin));
    }
    for(let j=0;j<h;j++) mask.set(piece.data.subarray(j*w,(j+1)*w),(v+j)*width+u);
    if (item.region.textured && item.region.evidence==="dark") {
      // Exclude the neighbouring white characters and decorative outline
      // from the donor map, including a margin around each candidate patch.
      const highlights=new Uint8Array(mask.length);
      for (let i=0;i<mask.length;i++) {
        highlights[i]=Math.min(data[i*4],data[i*4+1],data[i*4+2])>95 ? 1 : 0;
      }
      const blocked=M.dilate(highlights,width,height,10);
      for (let i=0;i<mask.length;i++) if (blocked[i]) source[i]=0;
      ensure(source.some(Boolean),"No safe dark donors for inpainting");
    }
    if (item.region.category==="small" && !item.region.bands) {
      for (let i=0;i<mask.length;i++) if (Math.max(data[i*4],data[i*4+1],data[i*4+2])<110 || Math.min(data[i*4],data[i*4+1],data[i*4+2])>225) source[i]=0;
    }
    if(item.region.bands) {
      // Keep Studio from sourcing another stroke or a neighbouring spike.
      const forbidden=new Uint8Array(mask.length);
      const whiteOnly=item.appearance?.glow && item.region.category!=="small";
      for(let i=0;i<mask.length;i++) {
        const r=data[4*i],g=data[4*i+1],b=data[4*i+2];
        const avoid=item.region.evidence==="shaded" ? Math.max(r,g,b)-Math.min(r,g,b)>42 || Math.min(r,g,b)<24 : item.region.evidence==="gold note" ? Math.min(r,g,b)<155 || Math.max(r,g,b)-Math.min(r,g,b)>40 : whiteOnly ? Math.min(r,g,b)<247 :
          item.region.evidence!=="dark" && Math.max(r,g,b)<(item.region.category==="small"?104:130);
        forbidden[i]=mask[i] || avoid ? 1 : 0;
      }
      const halo=M.dilate(forbidden,width,height,whiteOnly ? 12 : item.region.evidence==="gold note" ? 3 : 6);
      for(let i=0;i<source.length;i++) if(halo[i]) source[i]=0;
      ensure(source.some(Boolean),"Insufficient inpaint sample");
    }
    // A transparent bubble can straddle a horizontal panel edge. Restrict
    // native patch search to the corresponding side of a confirmed edge.
    const cuts=[0];
    if(item.region.bands && item.region.category!=="small" && width-w>=34){
      const side=(j,x)=>{
        let sum=0;
        for(let i=0;i<10;i++)sum+=data[(j*width+x+i)*4+1];
        return sum/10;
      };
      for(let j=14;j<height-14;j++){
        const a=side(j,u-13)-side(j-2,u-13);
        const b=side(j,u+w+3)-side(j-2,u+w+3);
        if(Math.abs(a)>32 && Math.abs(b)>32 && a*b>0 && j-cuts.at(-1)>22)cuts.push(j);
      }
    }
    if(item.region.evidence==="shaded" && width-w>=42) {
      cuts.length=1;
      for(let j=28;j<height-15;j+=28)cuts.push(j);
    }
    cuts.push(height);
    const output=new Uint8ClampedArray(data);
    for(let i=1;i<cuts.length;i++){
      const start=cuts[i-1]*width,end=cuts[i]*width;
      if(!mask.subarray(start,end).some(Boolean))continue;
      const tile=await TypeRInpaint.inpaint({data:data.slice(4*start,4*end),width,height:cuts[i]-cuts[i-1],
        mask:mask.slice(start,end),source:source.slice(start,end)},{},()=>{});
      ensure(tile?.length===(end-start)*4,"Invalid native inpaint band");
      output.set(tile,start*4);
    }
    ensure(output?.length===data.length,"Invalid native inpaint result");
    if (item.region.textured && item.region.evidence==="dark") {
      for (let i=0;i<mask.length;i++) {
        if (mask[i]) ensure(Math.min(output[4*i],output[4*i+1],output[4*i+2])<155,
          "Inpainting copied bright fragments onto a dark background");
      }
    }
    // Forward the unmodified TypeR output to the editor's own clean layer.
    const pixels=rows(output,width,u,v,w,h);
    const colour={r:pixels[0],g:pixels[1],b:pixels[2]};
    return {...piece,pixels,colour,plain:true};
  }

  async function clean(doc, work) {
    const plain = [];
    for (const item of work) {
      for (const piece of item.pieces) {
        plain.push(piece.plain ? piece : await inpaint(doc,item,piece));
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
        const rgb=a.pixels ? a.pixels.subarray(i*4,i*4+3) : [a.colour.r,a.colour.g,a.colour.b];
        ensure(rgb.every((v,c)=>Math.abs(pixels[p+c]-v)<=1),"Residual pixels inside native fill mask");
      }
    }
  }

  async function paste(doc,item,frameWidth) {
    const {entry,body} = item;
    const [x,y] = item.region.anchor || center(body.bounds);
    const [l,,r] = body.bounds;
    const [sx,sy] = body.seed;
    O.wandAt(sx,sy,"replace",false);
    const capture=JSON.parse(H.smartPasteCapture({trigger:{source:"manual",lastSource:"wand",lastClick:{x:sx,y:sy}}}));
    ensure(capture.documentId===doc.id && capture.selectionBounds,"Smart Paste capture failed");
    const profile=styles.get(entry.prefix);
    ensure(!styles.size || profile,"No matching style for "+entry.prefix);
    const style = {...P.app.textDefaults};
    const params=profile ? structuredClone(profile.textProps) :
      P.paramsFromStyle(style,entry.text,null,style.size);
    const lt=params.layerText;
    const ts=lt.textStyleRange[0].textStyle;
    const face=fonts.get(ts.fontPostScriptName);
    ensure(face?.ready && !fonts.isMissing(ts.fontPostScriptName),"Missing TypeR font "+ts.fontPostScriptName);
    if (profile) {
      lt.textKey=entry.text;
      for (const runs of [lt.textStyleRange,lt.paragraphStyleRange]) {
        runs[0].from=0;
        runs[0].to=entry.text.length;
      }
    }
    const colour=item.pieces[0].colour;
    if (item.region.evidence==="dark" && profile && ts.color?.red<128 && !item.lightOnDark) {
      throw new Error("Dark profile text on dark background. Consider --light-on-dark");
    }
    if (item.lightOnDark && item.region.evidence==="dark" || !profile && colour && (colour.r*.299+colour.g*.587+colour.b*.114)<128) {
      ts.color={red:255,green:255,blue:255};
    }
    // Smart Paste resolves implied sizes to the nominal profile size on
    // commit. Measure the same nominal size before the first fitting trial.
    if ((settings.shape || settings.fit) && ts.impliedFontSize) ts.impliedFontSize=ts.size;
    const singleWord=!/\s/u.test(entry.text);
    if (singleWord) frameWidth=Math.max(frameWidth,.88);
    if (item.region.textured && !singleWord) frameWidth=Math.min(frameWidth,.62);
    lt.textClickPoint={horizontal:0,vertical:0};
    lt.textShape=[{textType:"box",orientation:"horizontal",box:{
      width:(r-l)*frameWidth,height:1,autoHeight:true,verticalAlign:"center"}}];
    if(item.appearance?.fill){
      const {r:red,g:green,b:blue}=item.appearance.fill;
      ts.color={red,green,blue};
    }
    const stroke=item.appearance?.stroke ?
      {...item.appearance.stroke,enabled:true,position:"outer",opacity:100} : (item.appearance?.glow || item.region.bands && item.lightOnDark && item.region.evidence==="dark") ? null : profile?.stroke?.enabled ? structuredClone(profile.stroke) : null;
    let original=P.newTextLayer(doc,params,stroke,entry.text);
    // Ask the Studio compositor for another layout if it stranded punctuation.
    // Neither candidate inserts breaks nor edits the source string.
    const isolated=layer=>{
      const {lines}=P.layoutLayer(layer,doc);
      return lines.length>1 && lines.some(line=>/^\p{P}+$/u.test(line.runs.map(run=>run.text).join("").trim()));
    };
    if (isolated(original) && frameWidth<.88) {
      lt.textShape[0].box.width=(r-l)*.88;
      const wider=P.newTextLayer(doc,params,stroke,entry.text);
      if (!isolated(wider)) original=wider;
    }
    if ((settings.shape || settings.fit) && (["bubble","rectangle"].includes(item.region.category) || item.region.bands)) {
      original=typerShapes.choose(doc,item,original,x,y,times);
    }
    const started=performance.now();
    const layer=P.centredOn(original,doc,x,y);
    times.center+=performance.now()-started;
    const session={plan:{autoClean:false},text:{params:layer.params,stroke,target:{x,y}},layerName:entry.text};
    const result=JSON.parse(H.smartPasteCommit({documentId:doc.id,sessions:[session]}));
    ensure(result.layerIds?.length===1,"Smart Paste did not create exactly one layer");
    item.id=result.layerIds[0];
    item.originalSize=ts.size;
    item.font=ts.fontPostScriptName;
    if (profile || item.fit) item.profileParams=structuredClone(getLayer(doc,item.id).params);
    ensure(getLayer(doc,item.id)?.kind==="text","Smart Paste returned an invalid layer");
    O.deselect();
  }

  function withEffects(layer,item) {
    const look=item.appearance;
    if(!look?.gradient && !look?.glow) return layer;
    const effects={...layer.effects};
    if(look.gradient) {
      const {top,bottom}=look.gradient;
      effects.gradientOverlay={...P.fxDefault("gradientOverlay"),angle:90,
        stops:[{at:0,...bottom,a:1},{at:1,...top,a:1}]};
    }
    if(look.glow) effects.outerGlow={...P.fxDefault("outerGlow"),...look.glow};
    return {...layer,effects,raster:null};
  }

  function centerLast(doc,item) {
    const O=P.ops, id=item.id;
    const [left,top,right,bottom]=item.body.bounds;
    const [xMid,yMid]=item.region.anchor || center(item.body.bounds);
    const rect={left,top,right,bottom,xMid,yMid};
    const anchored=item.region.bands || item.region.group || item.region.textured ||
      item.region.category!=="bubble";
    O.deselect();
    O.selectLayer(id);
    ensure(doc.state.activeIds.length===1 && doc.state.activeIds[0]===id,"Cannot select text for Center");
    const before=P.boxOf(getLayer(doc,id),doc);
    const align=explicit=>H.alignTextLayerToSelection(explicit?{placements:[{id,rect}]}:{});
    let why=align(anchored);
    const box=P.boxOf(getLayer(doc,id),doc);
    const dx=box.xMid-xMid,dy=box.yMid-yMid;
    if(!anchored && !why){
      if(Math.abs(dx)>.12*(right-left) || Math.abs(dy)>.12*(bottom-top) ||
        box.left<=left || box.top<=top || box.right>=right || box.bottom>=bottom) why="outside body";
      if(!why && item.fit) {
        try {typerShapes.validate(item,P.layoutLayer(getLayer(doc,id),doc));}
        catch {why="clearance";}
      }
    }
    if(why) ensure(!align(true),"Studio Center failed");
    const final=P.boxOf(getLayer(doc,id),doc);
    item.center={mode:anchored||why?"placement":"opened",retry:why||null,
      dx:final.xMid-before.xMid,dy:final.yMid-before.yMid};
    if(!anchored && !why) item.optical=[final.xMid,final.yMid];
  }

  function verify(doc,item) {
    const layer=getLayer(doc,item.id), text=layer.params.layerText;
    const layout=P.layoutLayer(layer,doc), box=P.boxOf(layer,doc);
    const style=text.textStyleRange[0].textStyle;
    const [l,t,r,b]=item.body.bounds;
    const [cx,cy]=item.optical || item.region.anchor || center(item.body.bounds);
    ensure(!layout.overflow && box.left>l && box.top>t && box.right<r && box.bottom<b,
           "Text exceeds native body for entry "+item.entry.index+" "+JSON.stringify([box,l,t,r,b,style.size,layout.overflow]));
    ensure(norm(text.textKey)===norm(item.entry.text),"Native reflow changed the wording");
    ensure(style.fontPostScriptName===item.font && fonts.get(item.font)?.ready,"Unexpected font");
    ensure(Math.abs(box.xMid-cx)<1 && Math.abs(box.yMid-cy)<1,"Native centering check failed");
    typerShapes.validate(item,layout);
    item.finalText=text.textKey;
    item.finalSize=style.size;
    item.finalBox=box;
    return {appearance:item.appearance,stroke:layer.stroke,effects:layer.effects,center:item.center,fit:item.fit,entry:item.entry.index,layer:item.id,body:item.body,maskSource:item.source,
      masks:item.pieces.map(a=>({box:areaBox(a),mode:a.plain?(a.pixels?"fillPlain-gradient":"fillPlain"):"TypeRInpaint.inpaint"})),
      color:style.color,font:item.font,initialSize:item.originalSize,harmonizedSize:item.suggestedSize,size:style.size,box,
      prefix:item.entry.prefix,horizontalScale:style.horizontalScale,verticalScale:style.verticalScale,
      leading:text.paragraphStyleRange[0].paragraphStyle.autoLeadingPercentage,
      lines:layout.lines.map(line=>line.runs.map(run=>run.text).join(""))};
  }

  window.typerJob={
    async configure(opts){
      settings=opts;
      await typerShapes.configure(opts);
    },
    fileInput(){
      input=document.createElement("input");
      input.type="file";
      return input;
    },
    async profile(mapping){
      const loaded=[];
      for (const [prefix,style] of Object.entries(mapping)) {
        const s=style.textProps.layerText.textStyleRange[0].textStyle;
        const ps=s.fontPostScriptName;
        await fonts.ensure(ps,s.fontName,s.fontName,s.fontStyleName);
        const face=fonts.get(ps);
        ensure(face?.ready && face.postScriptName===ps && !face.guessed && !fonts.isMissing(ps),
          "TypeR could not load exact face "+ps);
        styles.set(prefix,style);
        loaded.push({prefix,name:style.name,font:ps,source:face.source,size:s.size});
      }
      return loaded;
    },
    async open(name,bytes){
      const f=file(name,bytes);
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
      let start=performance.now();
      const work=tasks.map(item=>{try{return {...item,body:analyzeBody(doc,item.region)}}catch(e){throw new Error("Body "+item.entry.index+": "+e)}});
      times.body+=performance.now()-start;
      start=performance.now();
      try{masks(doc,work)}catch(e){throw new Error("Mask: "+e)}
      times.mask+=performance.now()-start;
      start=performance.now();
      try{await clean(doc,work)}catch(e){throw new Error("Cleaning: "+e)}
      times.clean+=performance.now()-start;
      start=performance.now();
      const nested=times.generation+times.evaluation+times.center;
      for (const item of work) try {await paste(doc,item,frameWidth)}catch(e){throw new Error("Paste "+item.entry.index+": "+e)}
      times.paste+=performance.now()-start-(times.generation+times.evaluation+times.center-nested);
      records.set(doc,work);
      ensure(new Set(work.map(i=>i.id)).size===tasks.length,"Duplicate layer ids");
      return work.length;
    },
    async harmonize(){
      const started=performance.now();
      const result=await window.TypeRHarmonize.run(documents,{rules:{refit:true}});
      times.harmony=performance.now()-started;
      const final=performance.now();
      const pages=[];
      for(const doc of documents){
        await A.switchDoc(doc);
        ensure(P.app.doc===doc,"Document switch failed");
        const work=records.get(doc);
        const layers=doc.state.layers.slice();
        for (const item of work) {
          const pos=layers.findIndex(l=>l.id===item.id);
          ensure(pos>=0,"Harmonization lost a layer");
          const fitted=layers[pos].params.layerText.textStyleRange[0].textStyle.size;
          item.suggestedSize=fitted;
          if(item.fit){
            // The plan is specific to this body and ranked shape. Keep the
            // harmonizer's change only when it preserves that exact fit.
            const original=item.profileParams.layerText, next=layers[pos].params.layerText;
            item.fit.restored=JSON.stringify(next)!==JSON.stringify(original);
            if(item.fit.restored) layers[pos]={...layers[pos],params:item.profileParams,raster:null};
            layers[pos]=typerShapes.finish(doc,item,layers[pos]);
            const box=P.boxOf(layers[pos],doc);
            const [cx,cy]=item.region.anchor || center(item.body.bounds);
            if(Math.abs(box.xMid-cx)>.01 || Math.abs(box.yMid-cy)>.01)
              layers[pos]=P.centredOn(layers[pos],doc,cx,cy);
            continue;
          }
          const orphan=P.layoutLayer(layers[pos],doc).lines.some(line=>/^\p{P}+$/u.test(line.runs.map(run=>run.text).join("").trim()));
          if (item.profileParams && (fitted>item.originalSize || (orphan && fitted===item.originalSize))) {
            // Keep Studio's original profile layout when a sparse page would
            // otherwise enlarge the font beyond the publisher's preset.
            layers[pos]={...layers[pos],params:item.profileParams};
          }
          layers[pos]=P.centredOn(layers[pos],doc,...(item.region.anchor || center(item.body.bounds)));
        }
        const items=new Map(work.map(i=>[i.id,i]));
        O.setLayers(layers.map(l=>items.has(l.id)?withEffects(l,items.get(l.id)):l),"Apply native text styles");
        if(settings.center) for(const item of work) centerLast(doc,item);
        pages.push(work.map(i=>verify(doc,i)));
      }
      const {texts,resized,smaller,tight,read,unread,fonts:faces}=result;
      times.center+=performance.now()-final;
      return {pages,times,harmonization:{texts,resized,smaller,tight,read,unread,fonts:faces}};
    },
    async select(index){
      current=documents[index];
      await A.switchDoc(current);
      ensure(current===P.app.doc,"Wrong export page");
    },
    async readback(name,bytes){
      const expected=records.get(current);
      const f=file(name,bytes);
      await O.openBlob(f,name);
      const doc=P.app.doc;
      ensure(doc!==current && doc.name===name,"Could not reopen native PSD");
      const texts=doc.state.layers.filter(l=>l.kind==="text");
      ensure(texts.length===expected.length,"PSD text layer count changed");
      const actual=texts.map(l=>l.params.layerText);
      const boxes=texts.map(l=>P.boxOf(l,doc));
      for(const item of expected) {
        const index=actual.findIndex((t,i)=>Math.abs(boxes[i].xMid-item.finalBox.xMid)<1.5
          && Math.abs(boxes[i].yMid-item.finalBox.yMid)<1.5 && norm(t.textKey)===norm(item.entry.text)
          && t.textStyleRange[0].textStyle.fontPostScriptName===item.font
          && Math.abs(t.textStyleRange[0].textStyle.size-item.finalSize)<.05
          && t.textKey.replace(/\r\n?/g,"\n").trim()===item.finalText.replace(/\r\n?/g,"\n").trim());
        ensure(index>=0,"PSD text or font changed");
        const reopened=texts[index];
        if(item.appearance?.gradient) {
          const fx=reopened.effects?.gradientOverlay, expected=getLayer(current,item.id).effects.gradientOverlay;
          ensure(fx?.stops?.length===2 && fx.stops.every((stop,i)=>["r","g","b"].every(
            k=>Math.abs(stop[k]-expected.stops[i][k])<=1)), "PSD lost gradient stops");
        }
        if(item.appearance?.glow) ensure(reopened.effects?.outerGlow?.enabled,"PSD lost outer glow");
        if(item.appearance?.stroke) ensure(Math.abs(reopened.stroke?.size-item.appearance.stroke.size)<.1,"PSD lost stroke");
        texts.splice(index,1);
        actual.splice(index,1);
        boxes.splice(index,1);
      }
      await A.switchDoc(current);
      return expected.length;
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
        const handle=await root.getFileHandle(crypto.randomUUID()+".png",{create:true});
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
      return bytes.toBase64();
    }
  };
  return true;
})()
