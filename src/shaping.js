// Live Studio 0.1.11 adapter. No locally generated line breaks or font metrics.
(() => {
  const P = TypeRPhotoshop, core = TypeRHarmonize.core;
  const norm = s => s.replace(/\s+/gu," ").trim();
  const style = layer => layer.params.layerText.textStyleRange[0].textStyle;
  const lines = layout => layout.lines.map(l=>l.runs.map(r=>r.text).join("").trim());
  const round = n => Math.round(n*100)/100;
  let engine, options;
  async function configure(settings) {
    options=settings;
    if (!options.shape) return;
    // The engine belongs to Studio's same-origin preview component. Locate
    // the loaded module by capability, never a bundle number or hook index.
    for (let attempt=0;attempt<80;attempt++) {
      const el=document.querySelector("#panel-frame")?.contentDocument?.querySelector(".preview-textshaper");
      const key=el && Object.keys(el).find(k=>k.startsWith("__reactFiber"));
      for (let p=key && el[key];p;p=p.return) {
        for (const component of [p,p.alternate]) {
          for (let h=component?.memoizedState;h;h=h.next) {
            const mod=h.memoizedState;
            if (typeof mod?.generateTextShapeRVariants==="function" && typeof mod.visibleWidth==="function") {
              engine=mod;
              return;
            }
          }
        }
      }
      await new Promise(resolve=>setTimeout(resolve,50));
    }
    throw Error("TextShapeR preview module unavailable in Studio. Verify the build and inline preview.");
  }

  // Convert the detector's contour into runs for the native harmonizer.
  // This preserves distinct lobes even if a wand selection spans both.
  function space(item,cx,cy) {
    const [l,t,r,b]=item.body.bounds;
    const path=item.region.outline;
    const runs=Array.from({length:b-t},()=>[]);
    for(let i=0;i<path.length;i++){
      const [x,y]=path[i], [u,v]=path[(i+1)%path.length];
      for(let j=Math.max(t,Math.min(y,v));j<Math.min(b,Math.max(y,v));j++){
        const at=x+(j+.5-y)*(u-x)/(v-y);
        runs[j-t].push(Math.max(l,Math.min(r,at)));
      }
    }
    for(const row of runs) row.sort((a,b)=>a-b);
    const room=core.roomAt({runs,top:t,height:b-t},cx,cy);
    if (!(core.narrowest(room,cy-1,cy+1)>0)) throw Error("Unusable body centre");
    return room;
  }

  // Calculate clearance for each actual ink band, including punctuation.
  function metrics(layout,room,padding) {
    const bands=layout.lines.map(l=>[l.baseline-l.m.ascent,l.baseline+l.m.descent]);
    const caps=core.capsOf(room,bands,padding);
    const widths=layout.lines.map(l=>l.m.inkRight-l.m.inkLeft);
    const used=layout.lines.map(l=>2*Math.max(room.cx-l.x-l.m.inkLeft,l.x+l.m.inkRight-room.cx));
    const slack=Math.min(...caps.map((cap,i)=>(cap-used[i])/2));
    return {safe:!layout.overflow && slack>=0,slack,widths};
  }

  function evaluate(doc,base,variant,item,room,policy) {
    const original=style(base).size;
    const {cx:x,cy:y}=room;
    const cache=new Map();
    const at=size=>{
      if(cache.has(size)) return cache.get(size);
      // Studio scales the displayed (implied) size. The imported JSON may
      // contain a different nominal size, which is what layoutLayer renders.
      const shown=style(base).impliedFontSize || original;
      const layer=P.harmonized(base,doc,{ratio:size===original?1:size/shown,x,y});
      const layout=P.layoutLayer(layer,doc);
      const m=metrics(layout,room,policy.pad+1.5);
      const exact=norm(lines(layout).join(" "))===norm(item.entry.text);
      const result={layer,layout,...m,safe:m.safe && exact,size};
      cache.set(size,result);
      return result;
    };
    let chosen=at(original);
    if (options.fit) {
      let lo=chosen.safe?Math.ceil(original):Math.ceil(original*options.minScale);
      let hi=chosen.safe?Math.floor(original*policy.max):Math.ceil(original)-1;
      // Bounded search. Each trial scales and centres a transient native
      // layer. No font edits or history entries are made in the document.
      for(let step=0;lo<=hi && step<8;step++){
        const mid=Math.floor((lo+hi)/2), test=at(mid);
        if(test.safe){chosen=test;lo=mid+1;} else hi=mid-1;
      }
    }
    // A short reply can still leave several ems of clearance on every
    // side at the dialogue ceiling. Spend some of that space without
    // letting it attain shout proportions. Keep connected bodies in sync.
    if(options.fit && policy.sparse && chosen.safe && chosen.slack>1.9*chosen.size
        && chosen.layout.lines.length<=3 && /[\p{L}\p{N}]/u.test(item.entry.text)){
      const limit=Math.min(options.sparseScale, options.shoutScale,
        policy.max+Math.min(.46,(chosen.slack/chosen.size-1.9)*.31));
      const size=Math.floor(original*limit);
      if(size>chosen.size){
        const test=at(size);
        if(test.safe && test.slack>=original*.6) chosen=test;
      }
    }
    const {layout,widths,safe,size,slack}=chosen;
    const printed=lines(layout), widest=Math.max(...widths);
    const ratio=Math.min(...widths)/widest;
    const punctuation=printed.length>1 && printed.some(line=>/^\p{P}+$/u.test(line));
    const stranded=printed.length>1 && printed.some((line,i)=>i>0 && widths[i]<widest*.46 && !/\s/u.test(line));
    const edge=widths.length>=3 ? Math.max(0,(widths[0]+widths.at(-1))/2/widest-.85) : 0;
    const aspect=layout.box.height/layout.box.width;
    const stack=printed.length>=3 && printed.every(line=>!/[\s]/u.test(line));
    const penalty=(stack?.65:0)+(punctuation?4:0)+(stranded?.35:0)+Math.max(0,.46-ratio)+edge+
      Math.max(0,aspect-1.07)*.8+Math.max(0,.45-aspect)*.45;
    const score=Math.log(size/original)-penalty-.035*variant.rank;
    return {layer:chosen.layer,ok:safe && !punctuation,score,
      ideal:safe && penalty<.16 && size>=.98*original,
      report:{rank:variant.rank,nativeScore:variant.score,lines:printed,size:round(style(chosen.layer).size),
        safe,slack:round(slack),widths:widths.map(round),score:round(score),iterations:cache.size}};
  }

  function choose(doc,item,original,x,y,times) {
    const start=performance.now();
    const room=space(item,x,y);
    const [l,t,r,b]=item.body.bounds;
    const shout=options.specific && item.emphasis;
    const note=item.region.bands && item.region.category==="small" && (item.region.text[3]-item.region.text[1]<90 || item.entry.text.length>12);
    const policy={sparse:!note && options.specific && !shout && !item.region.group,max:note?1:shout?options.shoutScale:options.normalScale,
      pad:Math.max(4,Math.min(r-l,b-t)*(shout?.095:.105))};
    item.room=room;
    const text=item.entry.text;
    let variants=[], profile=false;
    if(options.shape){
      const layout=P.layoutLayer(original,doc);
      const native=JSON.parse(P.host.getCurrentSelectionShape({samples:21}));
      const bounds=native.bounds;
      profile=Boolean(bounds && !item.region.group &&
        [bounds.left-l,bounds.top-t,bounds.right-r,bounds.bottom-b].every(n=>Math.abs(n)<8));
      item.selectionShape=profile?native:null;
      const source=lines(layout);
      const units=Math.max(...source.map(s=>engine.visibleWidth(s)));
      const calibration=units>0?{unitPx:layout.box.width/units,
        linePx:layout.box.height/(source.length-1+(/[gjpqyç()]/u.test(text)?.8:.62))}:null;
      variants=engine.generateTextShapeRVariants(text,{
        profile:"balanced",limit:options.limit,allowHyphenation:false,
        width:r-l,height:b-t,shapeProfile:profile?native:null,calibration
      }).slice(0,options.limit).map((v,i)=>({...v,rank:i+1}));
    }
    times.generation+=performance.now()-start;
    const trial=performance.now();
    const tested=[];
    for(const v of variants){
      if(!v.text || norm(v.text)!==norm(text)) continue;
      const params=structuredClone(original.params), lt=params.layerText;
      lt.textKey=v.text.replace(/\r?\n/g,"\r");
      for(const runs of [lt.textStyleRange,lt.paragraphStyleRange]) runs[0].to=lt.textKey.length;
      lt.textShape=[{textType:"point",orientation:"horizontal"}];
      const base=P.newTextLayer(doc,params,original.stroke,text);
      const test=evaluate(doc,base,v,item,room,policy);
      tested.push(test);
      if(options.prefer && v.rank===1 && test.ideal) break;
    }
    if(!tested.some(v=>v.ok)) tested.push(evaluate(doc,original,{rank:0},item,room,policy));
    const best=tested.filter(v=>v.ok).sort((a,b)=>b.score-a.score)[0];
    if(!best) throw Error("No safe native fit "+JSON.stringify(tested.map(v=>v.report)));
    item.fit={rank:best.report.rank,selectionProfile:profile,generated:variants.length,
      candidates:tested.map(v=>v.report),padding:round(policy.pad),targetSize:style(best.layer).size};
    times.evaluation+=performance.now()-trial;
    return best.layer;
  }

  // Only the final, committed face and size calibrate the new recommendation.
  // Never rank suggestions by font size here. A smaller retry asks Studio again.
  function finishDefault(doc,item,layer) {
    if(!options.post || !options.shape || !options.prefer || !item.fit) return layer;
    const [l,t,r,b]=item.body.bounds;
    const {cx,cy}=item.room;
    const start=style(layer).size;
    const lower=options.fit?Math.min(start,Math.ceil(item.originalSize*options.minScale)):start;
    const history=[];
    const old=item.fit;
    let size=start;
    for(let pass=0;pass<32 && size>=lower;pass++,size--){
      const scaled=size===start ? layer : P.harmonized(layer,doc,{
        ratio:size/(style(layer).impliedFontSize||start),x:cx,y:cy});
      const layout=P.layoutLayer(scaled,doc);
      const printed=lines(layout);
      const units=Math.max(...printed.map(s=>engine.visibleWidth(s)));
      const text=item.entry.text;
      const calibration=units>0 ? {unitPx:layout.box.width/units,
        linePx:layout.box.height/(printed.length-1+(/[gjpqyç()]/u.test(text)?.8:.62))}:null;
      const variants=engine.generateTextShapeRVariants(text,{
        profile:"balanced",limit:options.limit,allowHyphenation:false,
        width:r-l,height:b-t,shapeProfile:item.selectionShape,calibration
      });
      const v=variants[0];
      const attempt={size,generated:variants.length,first:v?.text};
      history.push(attempt);
      if(!v?.text || norm(v.text)!==norm(text)) {attempt.rejected="wording or empty";break;}
      const params=structuredClone(scaled.params), lt=params.layerText;
      lt.textKey=v.text.replace(/\r?\n/g,"\r");
      for(const runs of [lt.textStyleRange,lt.paragraphStyleRange]) runs[0].to=lt.textKey.length;
      lt.textShape=[{textType:"point",orientation:"horizontal"}];
      const candidate=P.centredOn({...layer,params,raster:null},doc,cx,cy);
      const result=P.layoutLayer(candidate,doc), output=lines(result);
      const m=metrics(result,item.room,old.padding);
      if(!m.safe || norm(output.join(" "))!==norm(text) ||
         output.some(line=>/^\p{P}+$/u.test(line)) && output.length>1) {
        attempt.rejected="clearance or text";
        continue;
      }
      const report={rank:1,nativeScore:v.score,lines:output,size:style(candidate).size,
        safe:true,slack:round(m.slack),widths:m.widths.map(round),iterations:history.length};
      item.fit={...old,preFit:old,rank:1,postFit:true,attempts:history,
        generated:variants.length,candidates:[report],targetSize:report.size};
      return candidate;
    }
    old.postFit=false;
    old.attempts=history;
    old.review="No safe first recommendation within size limits. Earlier native layout retained.";
    return layer;
  }

  // Ask Studio for the first suggestion at a few different usable heights.
  // The original outline, margins, font and physical body never change.
  function wideDialogue(doc,item,seed,baseline) {
    const [l,t,r,b]=item.body.bounds, w=r-l, h=b-t;
    const old=item.fit, text=item.entry.text, room=item.room;
    const measured=style(seed).size;
    const note=item.region.bands && item.region.category==="small" && (item.region.text[3]-item.region.text[1]<90 || item.entry.text.length>12);
    const limit=note?1:item.emphasis?options.shoutScale:options.normalScale;
    const upper=Math.max(measured,Math.floor(item.originalSize*limit));
    const lower=Math.max(1,Math.ceil(item.originalSize*options.minScale),
      Math.ceil(style(baseline).size*.91));
    const base=P.layoutLayer(baseline,doc);
    const sparse=base.lines.length<=2 && base.box.width/w<.52;
    const ceiling=sparse && !note ? Math.max(upper,Math.floor(item.originalSize*
      Math.min(options.sparseScale,options.shoutScale))) : upper;
    const originalLines=lines(base);
    const score=(layout,size)=>{
      const a=layout.box.width/w, d=layout.box.height/h;
      const n=layout.lines.length;
      const goal=n===1?.55:n===2?.63:.71;
      const maxHeight=n<=2?.31:n<=4?.4:.49;
      const imbalance=Math.max(0,d/Math.max(a,.1)-.66);
      const widths=layout.lines.map(line=>line.m.inkRight-line.m.inkLeft);
      const short=n>=3 && widths.at(-1)<.39*Math.max(...widths) ? .12 : 0;
      return .58*Math.log(size/measured)-Math.abs(a-goal)*1.25-
        Math.max(0,d-maxHeight)*1.6-imbalance*.38-short;
    };
    let best={layer:baseline,score:score(base,style(baseline).size)};
    const audit={initialLines:originalLines,initialSize:style(baseline).size,probes:0,heightRatio:1};
    const samples=new Map();
    for(const factor of [1,.78,.58,.4]){
      let low=lower,high=ceiling;
      for(let count=0;low<=high && count<7;count++){
        const size=count===0 ? Math.max(low,Math.min(high,Math.round(measured))) :
          Math.floor((low+high)/2);
        if(!samples.has(size)){
          const scaled=P.harmonized(seed,doc,{ratio:size/(style(seed).impliedFontSize||measured),x:room.cx,y:room.cy});
          const layout=P.layoutLayer(scaled,doc), printed=lines(layout);
          const units=Math.max(...printed.map(s=>engine.visibleWidth(s)));
          const calibration=units>0?{unitPx:layout.box.width/units,
            linePx:layout.box.height/(printed.length-1+(/[gjpqyç()]/u.test(text)?.8:.62))}:null;
          samples.set(size,{scaled,calibration});
        }
        const {scaled,calibration}=samples.get(size);
        const variants=engine.generateTextShapeRVariants(text,{
          profile:"balanced",limit:options.limit,allowHyphenation:false,width:w,height:h*factor,
          shapeProfile:item.selectionShape,calibration});
        const first=variants[0];
        audit.probes++;
        if(!first?.text || norm(first.text)!==norm(text)) break;
        const params=structuredClone(scaled.params), lt=params.layerText;
        lt.textKey=first.text.replace(/\r?\n/g,"\r");
        for(const runs of [lt.textStyleRange,lt.paragraphStyleRange]) runs[0].to=lt.textKey.length;
        lt.textShape=[{textType:"point",orientation:"horizontal"}];
        const layer=P.centredOn({...seed,params,raster:null},doc,room.cx,room.cy);
        const layout=P.layoutLayer(layer,doc), output=lines(layout);
        const m=metrics(layout,room,old.padding+1);
        if(!m.safe || norm(output.join(" "))!==norm(text) ||
          (output.length>1 && output.some(s=>/^\p{P}+$/u.test(s)))){
          high=size-1;
          continue;
        }
        const value=score(layout,size);
        if(value>best.score+.015) {
          best={layer,score:value,factor,generated:variants.length,
            report:{rank:1,nativeScore:first.score,lines:output,size:style(layer).size,
              safe:true,slack:round(m.slack),widths:m.widths.map(round),iterations:count+1}};
        }
        low=size+1;
        if(output.length===1 && layout.box.width/w>.58) break;
      }
      if(originalLines.length===1 && !/\s/u.test(text)) break;
    }
    if(best.report){
      audit.heightRatio=best.factor;
      item.fit={...old,rank:1,postFit:true,generated:best.generated,
        candidates:[best.report],targetSize:best.report.size};
    }
    item.fit.wideDialogue=audit;
    return best.layer;
  }

  function finish(doc,item,layer) {
    const result=finishDefault(doc,item,layer);
    if(!options.wideDialogue || !options.fit || !item.fit?.postFit ||
       item.region.group || (!item.region.bands && (item.region.category!=="bubble" || item.region.textured))) return result;
    return wideDialogue(doc,item,layer,result);
  }

  function validate(item,layout) {
    if(!item.fit) return;
    const m=metrics(layout,item.room,item.fit.padding-.02);
    if(!m.safe || lines(layout).join("\n")!==item.fit.candidates.find(c=>c.rank===item.fit.rank).lines.join("\n"))
      throw Error("Final mismatch "+JSON.stringify([item.entry.index,m.slack,m.widths,style({params:item.profileParams}).size,item.fit.candidates.find(c=>c.rank===item.fit.rank),item.fit.restored]));
    item.fit.finalSlack=round(m.slack);
  }

  window.typerShapes={configure,choose,finish,validate};
  return true;
})()
