import { useState, useEffect } from 'react';
import { Form, Link, useSearchParams } from 'react-router';
import { and, eq, asc, sql } from 'drizzle-orm';
import { metaConfig, products, variants } from '~/db/schema';
import { resolveStore } from '~/lib/store.server';
import type { Route } from './+types/archive';
import css from '~/storefronts/mysterious-archive/theme.css?url';
import buyCss from '~/storefronts/mysterious-archive/buybox.css?url';
import BuyBox from '~/storefronts/mysterious-archive/BuyBox';
import { CompanyLine, LEGAL, LegalLinks, LegalPage } from '~/storefronts/mysterious-archive/legal';
import { readOwner, readSession, unreadCount } from '~/lib/ma-offers.server';
import { data as withHeaders } from 'react-router';
import { attribution, deviceFromRequest, geoFromContext, newVisitorSession, readVisitorHuman, readVisitorSession, shouldTrack, track, visitorCookie } from '~/lib/visitor.server';
import { presenceScript, vitalsScript } from '~/lib/vitals';
import { metaCookieHeaders, newMetaEventId, pixelScript, trackFunnelEvent } from '~/lib/meta.server';
import { barView, campaignLive, campaignPrice, previewCampaign, type CampaignPrice } from '~/lib/ma-campaign';
import { CampaignBar, CampaignPriceView } from '~/storefronts/mysterious-archive/CampaignBar';
import { BlackFridayBox } from '~/storefronts/mysterious-archive/BlackFridayBox';
import { bfAudience, blackFridayLive } from '~/lib/ma-popup.server';
export const links = () => [{rel:'stylesheet',href:css},{rel:'stylesheet',href:buyCss},{rel:'icon',type:'image/png',href:'/archive-icon.png'},{rel:'apple-touch-icon',href:'/archive-icon-180.png'}];
export const meta = () => [{title:'Mysterious Archive — Chrome Hearts & Collectible Objects'}];
// Clothing and bags stay in Shop Admin but are not part of the archive storefront (Alex's rule).
const isBag=(t:string)=>/\bbag|tote|pouch|backpack|clutch|duffle|duffel|crossbody/i.test(t);
const isClothing=(t:string)=>!isBag(t)&&!/beanie|\bhat\b|\bcap\b|trucker/i.test(t)&&/hoodie|sweatshirt|henley|t-shirt|\btee\b|shirt|knit|sweater|cardigan|blazer|jacket|coat|dress|skirt|trouser|pants|jeans|shorts/i.test(t);
/** Forward the loader's headers (no-store, visitor cookie) onto the document response. */
export function headers({loaderHeaders}:{loaderHeaders:Headers}){return loaderHeaders;}
let certCache:{at:number;v:any}|null=null;
export async function loader({request,context,params}:Route.LoaderArgs){
 const url=new URL(request.url), store=await resolveStore(context.db,context.hostname,url);
 if(store?.slug!=='mysterious-archive') throw new Response('Not found',{status:404});
 const certificates=params.handle==='certificates';
 // Alex 28 Nov: "delete all the certificates": the page is gone, old links land on the archive
 if(certificates) throw new Response(null,{status:301,headers:{Location:'/archive'+(url.searchParams.has('store')?'?store=mysterious-archive':'')}});
 const legal=params.handle&&Object.prototype.hasOwnProperty.call(LEGAL,params.handle)?params.handle:null;
 const readCerts=async()=>{if(certCache&&Date.now()-certCache.at<60_000)return certCache.v;const certs:any={};try{const env=context.cloudflare.env as any;const [o,m]=await Promise.all([env.MEDIA?.get('ma-certificates.json'),env.MEDIA?.get('ma-certificates-7259c9b78713c268cb84.json')]);if(o)Object.assign(certs,(await o.json() as any)?.items??{});if(m){for(const c of ((await m.json() as any)?.certificates??[])){if(c?.handle)certs[c.handle]={...(certs[c.handle]??{}),...(c.material?{material:c.material}:{}),...(c.condition?{condition:c.condition}:{})};}}certCache={at:Date.now(),v:certs};}catch{}return certs;};
 // Everything the page needs is asked for at once. The policy pages need none of the catalogue, so they ask for none of it.
 const rowsP=legal?Promise.resolve([] as {product:typeof products.$inferSelect;variant:typeof variants.$inferSelect}[]):context.db.select({product:products,variant:variants}).from(products).innerJoin(variants,eq(products.id,variants.productId)).where(and(eq(products.storeId,store.id),eq(products.status,'active'),eq(variants.isDefault,true))).orderBy(asc(products.title));
 const [rows,certs,sess,ownerHere,mcRows]=await Promise.all([rowsP,legal?Promise.resolve({} as any):readCerts(),readSession(context.db,store.id,request).catch(()=>null),readOwner(context.db,store.id,request).catch(()=>false),context.db.select({pixelId:metaConfig.pixelId}).from(metaConfig).where(eq(metaConfig.storeId,store.id)).limit(1).catch(()=>[] as {pixelId:string|null}[])]);
 const visible=rows.filter(r=>!isBag(r.product.title)&&!isClothing(r.product.title));
 // A hidden piece (clothing, bags) opens only by its own link, and only when products.direct_link is on for it; the catalogue never lists it.
 const selected=params.handle&&!certificates&&!legal?(visible.find(r=>r.product.handle===params.handle)??rows.find(r=>r.product.handle===params.handle&&r.product.directLink)??null):null;
 if(params.handle&&!certificates&&!legal&&!selected) throw new Response('Not found',{status:404});
let viewerEmail:string|null=sess?.email??null;
 let unread=0;
 // Live View: record this visit (not the owner's own browsing), keep the visitor cookie, and ship the heartbeat.
 try{unread=ownerHere?await unreadCount(context.db,store.id,{owner:true}):viewerEmail?await unreadCount(context.db,store.id,{email:viewerEmail}):0;}catch{}
 const tracked=shouldTrack(request,url)&&!ownerHere;
 const sessionId=tracked?(readVisitorSession(request)??newVisitorSession()):null;
 const resHeaders=new Headers();
 resHeaders.set('Cache-Control','no-store, must-revalidate');
 if(tracked&&sessionId){
  resHeaders.append('Set-Cookie',visitorCookie(sessionId,url));
  track(context.db,context.cloudflare.ctx,{storeId:store.id,sessionId,type:'view',path:url.pathname,geo:geoFromContext(context,request),device:deviceFromRequest(request),human:readVisitorHuman(request),...attribution(url)});
 }
 const vitals=tracked?`${vitalsScript()}\n${presenceScript(5000)}`:null;
 // Meta pixel + Conversions API for ads: PageView everywhere, ViewContent on a piece. Only for real visitors, only once a pixel is set in Shop Admin, and never allowed to break the page.
 let pixel:string|null=null;
 if(tracked){try{
  const mc=mcRows[0];
  if(mc?.pixelId){
   const pageViewEventId=newMetaEventId();
   pixel=pixelScript(mc.pixelId,{match:{externalId:sessionId},pageViewEventId});
   await trackFunnelEvent(context.db,context.cloudflare.env,context.cloudflare.ctx,{storeId:store.id,pixelId:mc.pixelId,request,url,name:'PageView',valueCents:0,currency:store.currency,contents:[],identity:{externalId:sessionId},eventId:pageViewEventId});
   if(selected){const vc=await trackFunnelEvent(context.db,context.cloudflare.env,context.cloudflare.ctx,{storeId:store.id,pixelId:mc.pixelId,request,url,name:'ViewContent',valueCents:selected.variant.priceCents,currency:store.currency,contents:[{id:selected.variant.id,quantity:1,itemPrice:selected.variant.priceCents}],identity:{externalId:sessionId}});if(vc)pixel=`${pixel}\n${vc}`;}
   for(const c of metaCookieHeaders(request,url))resHeaders.append('Set-Cookie',c);
  }
 }catch{pixel=null;}}
 const welcome={percent:store.welcomePopupPercent??10,enabled:store.welcomePopupEnabled!==false};
  // Black Friday box (Alex 28 Nov): only while BF50 + CHROMEFRIDAY are live; never to a signed-in customer, the owner or a bot. While it runs it replaces the welcome pop-up.
  const bfLive=legal?null:await blackFridayLive(context.db,store.id).catch(()=>null);
  const bf=bfAudience(bfLive,{signedIn:!!viewerEmail,owner:!!ownerHere,request,url});
 // Campaign (Black Friday): live only when switched on in stores.campaign and inside its window by this server's clock.
 // ?bfpreview=<percent|tiers|perk|none> draws a sample for the owner (owner session or x-ops-token) and never touches a price anywhere else:
 // the bag, checkout and Stripe read only the stored config.
 const now=Date.now();
 const wantPreview=url.searchParams.get('bfpreview');
 const opsWant=(context.cloudflare.env as unknown as {OPS_TOKEN?:string}).OPS_TOKEN??'';
 const mayPreview=!!wantPreview&&(ownerHere||(opsWant.length>=32&&request.headers.get('x-ops-token')===opsWant));
 const preview=mayPreview?previewCampaign(wantPreview!,now,Math.min(90,Math.max(1,Number(url.searchParams.get('bfpct'))||20))):null;
 const campaign=preview??campaignLive(store.campaign,now);
 const deals:Record<string,CampaignPrice>={};
 for(const r of [...visible,...(selected&&!visible.includes(selected)?[selected]:[])])deals[r.product.id]=campaignPrice(campaign,{priceCents:r.variant.priceCents,referenceCents:r.variant.referenceCents,sellable:r.variant.available>0&&!/not for sale/i.test(r.variant.label??'')});
 const bar=barView(campaign,!!preview);
 if(preview)resHeaders.set('X-Robots-Tag','noindex');
 return withHeaders({store,rows:visible,selected,certificates,legal,certs,viewerEmail,unread,vitals,pixel,welcome,bf,bfLive:!!bfLive,deals,bar,query:url.searchParams.has('store')?'?store=mysterious-archive':''},{headers:resHeaders});
}
export default function Archive({loaderData:{store,rows,selected,certificates,legal,certs,viewerEmail,unread,vitals,pixel,welcome,bf,bfLive,deals,bar,query}}:Route.ComponentProps){
 const price=(p:{id:string},v:{priceCents:number})=>deals[p.id]?.saleCents??v.priceCents;
 const [params]=useSearchParams();
 const [filter,setFilter]=useState(params.get('category')||'All pieces'),[search,setSearch]=useState(params.get('q')||''),[sort,setSort]=useState('Featured'),[photo,setPhoto]=useState(0);
 useEffect(()=>{setFilter(params.get('category')||'All pieces');setSearch(params.get('q')||'');},[params]);
 const nfs=(p:any,v:any)=>/not for sale/i.test(v?.label??'');
 const money=(n:number)=>new Intl.NumberFormat('en-US',{style:'currency',currency:store.currency,maximumFractionDigits:0}).format(n/100);
 const category=(title:string)=>/\bbag|tote|pouch|backpack|clutch|duffle|duffel|crossbody/i.test(title)?'Bags':!/beanie|\bhat\b|\bcap\b|trucker/i.test(title)&&/hoodie|sweatshirt|henley|t-shirt|\btee\b|shirt|knit|sweater|cardigan|blazer|jacket|coat|dress|skirt|trouser|pants|jeans|shorts/i.test(title)?'Clothing':/hat|beanie|cap/i.test(title)?'Hats':/belt|buckle/i.test(title)?'Belts & buckles':/sunglass/i.test(title)?'Eyewear':/shoe|boot|timberland/i.test(title)?'Footwear':'Jewelry';
 // Pieces Alex wants shown first in the default order; the LAST handle here is the very first card (2026-11-08: the $1,050 dagger).
 const PINNED=['dagger-pendant-with-pouch'];
 const list=rows.filter(r=>(filter==='All pieces'||category(r.product.title)===filter)&&r.product.title.toLowerCase().includes(search.toLowerCase())).sort((a,b)=>sort==='Price: low to high'?price(a.product,a.variant)-price(b.product,b.variant):sort==='Price: high to low'?price(b.product,b.variant)-price(a.product,a.variant):(PINNED.indexOf(b.product.handle)-PINNED.indexOf(a.product.handle))||(['Jewelry','Hats','Belts & buckles','Eyewear','Bags','Clothing','Footwear'].indexOf(category(a.product.title))-['Jewelry','Hats','Belts & buckles','Eyewear','Bags','Clothing','Footwear'].indexOf(category(b.product.title)))||a.product.title.localeCompare(b.product.title));
 return <div className="ma">{vitals?<script dangerouslySetInnerHTML={{__html:vitals}}/>:null}{pixel?<script dangerouslySetInnerHTML={{__html:pixel}}/>:null}{bar?<CampaignBar bar={bar}/>:<div className="ma-top">A private collection. An independent perspective.</div>}<header><Link className="ma-logo" to={'/archive'+query}><img src="/archive-logo-script.png" alt="Mysterious Archive"/></Link><Form method="get" action="/archive" className="ma-search">{query&&<input type="hidden" name="store" value="mysterious-archive"/>}<label>Search the archive<input name="q" aria-label="Search the archive" placeholder="Chrome Hearts, silver, leather…" value={search} onChange={e=>setSearch(e.target.value)}/></label></Form><div className="ma-header-links"><Link className="ma-hl-msg" to={'/archive/account'+query}>Messages{unread>0&&<b className="ma-badge" aria-label={unread+' unread'}>{unread}</b>}</Link><Link className="ma-hl-bag" to={'/cart'+query}><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 8h12l-1 12H7L6 8z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/></svg><span>Bag</span></Link></div></header><nav>{['All pieces','Jewelry','Hats','Belts & buckles','Eyewear','Footwear'].map(c=>selected||certificates||legal?<Link key={c} to={'/archive'+query+(query?'&':'?')+'category='+encodeURIComponent(c)}>{c}</Link>:<button key={c} className={filter===c?'active':''} onClick={()=>setFilter(c)}>{c}</button>)}</nav>
 {legal?<LegalPage def={LEGAL[legal]} query={query}/>:certificates?<main className="ma-certificates"><p className="ma-eyebrow">MYSTERIOUS ARCHIVE</p><h1>Authenticity & certificates</h1><p className="ma-cert-lead">Inspected. Authenticated. Part of the archive.</p><div className="ma-cert-layout"><section><h2>Our authentication record</h2><p>Each authenticated piece is inspected by Mysterious Archive. Our certificates record the individual item, its identifying details and its condition.</p><p><strong>Every order includes a printed physical Mysterious Archive certificate of authenticity.</strong></p><h2>What your certificate records</h2><ul><li>Item identification and photographic record</li><li>Visible hallmarks and distinguishing details</li><li>Materials and measurements recorded for the piece</li><li>Condition at inspection</li><li>Issuer</li></ul><p>The certificate belongs to the specific piece it describes.</p><p className="ma-cert-note">Certificates are issued independently by Mysterious Archive. They are not manufacturer certificates or gemstone laboratory reports.</p><Link className="ma-secondary" to={'/archive'+query}>Explore the collection</Link></section><article className="ma-certificate-sheet"><img src="/archive-logo-script.png" alt="Mysterious Archive"/><p className="ma-eyebrow">CERTIFICATE OF AUTHENTICITY</p><span className="ma-authenticated">✓ Authenticated</span><hr/><h3>Item identification</h3><p>Individual piece & photographic record</p><h3>Inspection record</h3><p>Hallmarks · materials · condition</p><h3>Independent inspection record</h3><p>Inspector · issuer</p><hr/><small>Certificate format shown for reference.</small></article></div>{rows.some(r=>certs[r.product.handle]?.image)&&<section className="ma-cert-gallery"><h2>Certificates in the archive</h2><div className="ma-grid">{rows.filter(r=>certs[r.product.handle]?.image).map(({product:p})=><div className="ma-card" key={p.id}><a className="ma-card-photo" href={certs[p.handle].image} target="_blank" rel="noreferrer"><img src={certs[p.handle].image} alt={'Certificate — '+p.title} loading="lazy"/></a><h3><Link to={'/archive/'+p.handle+query}>{p.title.replace(/^Chrome Hearts\s*/,'')}</Link></h3>{certs[p.handle].pdf&&<a href={certs[p.handle].pdf} target="_blank" rel="noreferrer">PDF</a>}</div>)}</div></section>}</main>:selected?<><main className="ma-detail"><div className="ma-product-title"><h1>Chrome Hearts</h1><p>{selected.product.title.replace(/^Chrome Hearts\s*/,'')}</p></div><div className="ma-gallery"><p className="ma-breadcrumb"><Link to={'/archive'+query}>The collection</Link> / {category(selected.product.title)}</p><div className="ma-main-photo"><img src={selected.product.images[photo]?.url||selected.product.images[0]?.url} alt={selected.product.title}/></div><div className="ma-thumbs">{selected.product.images.map((im,i)=><button key={im.url} onClick={()=>setPhoto(i)} aria-label={'View photo '+(i+1)}><img src={im.url} alt={im.alt}/></button>)}</div><div className="ma-photo-grid">{selected.product.images.map((im,i)=><button key={im.url} onClick={()=>setPhoto(i)} aria-label={'Enlarge product photo '+(i+1)}><img src={im.url} alt={im.alt} loading="lazy"/></button>)}</div></div><section className="ma-buy"><p className="ma-eyebrow">{category(selected.product.title)}</p><p>CHROME HEARTS</p><h1>{selected.product.title.replace(/^Chrome Hearts\s*/,'')}</h1><p className="ma-price">{nfs(selected.product,selected.variant)?'Archive only · Not for sale':deals[selected.product.id]?<CampaignPriceView deal={deals[selected.product.id]} currency={store.currency} big/>:money(selected.variant.priceCents)}</p><p>{selected.variant.label}</p>{bar?.perk&&!nfs(selected.product,selected.variant)?<p className="ma-bf-perk" style={{fontSize:12,letterSpacing:'.12em',textTransform:'uppercase',fontWeight:700,margin:'0 0 14px'}}>{bar.perk}</p>:null}<BuyBox item={{variantId:selected.variant.id,title:selected.product.title,image:selected.product.images[0]?.url??null,priceCents:price(selected.product,selected.variant),available:selected.variant.available,notForSale:nfs(selected.product,selected.variant),currency:store.currency}} query={query} viewerEmail={viewerEmail} certImage={certs[selected.product.handle]?.image??null} certPdf={certs[selected.product.handle]?.pdf??null}/><ul className="ma-trust"><li><strong>Authenticity guarantee.</strong> If a piece is ever proven not authentic, you receive a full refund.</li><li><strong>Signature on delivery.</strong> Every order requires a signature.</li></ul><details open><summary>Description</summary><div dangerouslySetInnerHTML={{__html:selected.product.description}}/></details><details><summary>Photographs & condition</summary><p>Photographs show the individual piece offered. Review the close-ups for markings, patina and signs of wear.</p></details></section></main>

<section className="ma-recs"><h2>You may also like</h2><div className="ma-grid">{rows.filter(r=>r.product.id!==selected.product.id).sort((a,b)=>(category(b.product.title)===category(selected.product.title)?1:0)-(category(a.product.title)===category(selected.product.title)?1:0)).slice(0,4).map(({product:p,variant:v})=><Link className="ma-card" key={p.id} to={'/archive/'+p.handle+query}><div className="ma-card-photo"><img src={p.images[0]?.thumb??p.images[0]?.url} alt={p.title} loading="lazy"/>{v.available<1&&<span>{nfs(p,v)?'Archive only':'Sold'}</span>}</div><p className="ma-brand">CHROME HEARTS</p><h3>{p.title.replace(/^Chrome Hearts\s*/,'')}</h3><strong>{nfs(p,v)?'Not for sale':deals[p.id]?<CampaignPriceView deal={deals[p.id]} currency={store.currency}/>:money(v.priceCents)}</strong></Link>)}</div></section>
<section className="ma-review"><h2>About this piece</h2><div className="ma-review-grid"><div><h3>The piece</h3><div dangerouslySetInnerHTML={{__html:selected.product.description}}/></div><div><h3>Materials</h3><ul>{certs[selected.product.handle]?.material&&<li>Material: {certs[selected.product.handle].material}</li>}<li>Category: {category(selected.product.title)}</li><li>Condition: {certs[selected.product.handle]?.condition??selected.variant.label}</li></ul><h3>Authentication</h3><p>Inspected and authenticated by Mysterious Archive. Our buyer guarantee: if a piece is ever proven not authentic, you receive a full refund.</p><h3>Delivery & packaging</h3><p>Shipped in Mysterious Archive packaging; some pieces arrive in our art-piece packaging. Signature required on delivery.</p><span className="ma-authenticated">✓ Authenticated</span></div></div></section></>:<><section className="ma-intro"><p className="ma-eyebrow">THE COLLECTION</p><h1>Objects worth finding.</h1><p>Chrome Hearts. Sterling silver. Leather. Collected with intention.</p></section><main className="ma-catalogue"><div className="ma-toolbar"><h2>{filter} <small>({list.length})</small></h2><select aria-label="Sort pieces" value={sort} onChange={e=>setSort(e.target.value)}><option>Featured</option><option>Price: low to high</option><option>Price: high to low</option></select></div><div className="ma-grid">{list.map(({product:p,variant:v})=><Link className="ma-card" key={p.id} to={'/archive/'+p.handle+query}><div className="ma-card-photo"><img src={p.images[0]?.thumb??p.images[0]?.url} alt={p.title} loading="lazy"/>{v.available<1&&<span>{nfs(p,v)?'Archive only':'Sold'}</span>}</div><p className="ma-brand">CHROME HEARTS</p><h3>{p.title.replace(/^Chrome Hearts\s*/,'')}</h3><p>{v.label}</p><strong>{nfs(p,v)?'Not for sale':deals[p.id]?<CampaignPriceView deal={deals[p.id]} currency={store.currency}/>:money(v.priceCents)}</strong></Link>)}</div>{!list.length&&<p>No pieces match your search.</p>}</main></>}
 <footer><img className="ma-footer-logo" src="/archive-logo-script.png" alt="Mysterious Archive"/><LegalLinks query={query}/><p>Independent archive of collectible pieces.</p><p>Chrome Hearts is a trademark of its respective owner. Mysterious Archive is an independent reseller.</p><CompanyLine/><small>© {new Date().getFullYear()} Mysterious Archive</small></footer>{bf&&!legal?<BlackFridayBox query={query} endsAt={bf.endsAt}/>:welcome?.enabled&&!legal&&!bfLive?<WelcomePopup percent={welcome.percent} query={query}/>:null}</div>;
}

/**
 * Welcome pop-up. Clean white card matching the archive. Offers a welcome
 * discount for an email or phone, shows once per visitor (localStorage),
 * dismissible, mobile-friendly. The % is a store setting passed from the loader.
 */
function WelcomePopup({percent,query}:{percent:number;query:string}){
 const [open,setOpen]=useState(false);
 const [email,setEmail]=useState('');
 const [phone,setPhone]=useState('');
 const [busy,setBusy]=useState(false);
 const [done,setDone]=useState<{code:string;percent:number}|null>(null);
 const [err,setErr]=useState('');
 useEffect(()=>{
  let seen=false;
  try{seen=localStorage.getItem('ma_welcome_v1')==='1';}catch{}
  if(seen)return;
  const t=setTimeout(()=>setOpen(true),3500);
  return()=>clearTimeout(t);
 },[]);
 const close=()=>{setOpen(false);try{localStorage.setItem('ma_welcome_v1','1');}catch{}};
 const submit=async(e:{preventDefault:()=>void})=>{
  e.preventDefault();
  if(busy)return;
  setErr('');setBusy(true);
  try{
   const body=new URLSearchParams();if(email)body.set('email',email);if(phone)body.set('phone',phone);
   const r=await fetch('/archive/api/subscribe'+query,{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded'},body});
   const j=await r.json() as any;
   if(j.ok){setDone({code:j.code,percent:j.percent});try{localStorage.setItem('ma_welcome_v1','1');}catch{}}
   else setErr(j.reason||'Please check what you entered.');
  }catch{setErr('Something went wrong. Try again.');}
  setBusy(false);
 };
 if(!open)return null;
 return <div role="dialog" aria-modal="true" aria-label="Welcome offer" onClick={close} style={{position:'fixed',inset:0,zIndex:9999,background:'rgba(20,18,16,.55)',display:'flex',alignItems:'center',justifyContent:'center',padding:'18px'}}>
  <div onClick={e=>e.stopPropagation()} style={{position:'relative',width:'100%',maxWidth:'420px',background:'#fff',borderRadius:'14px',boxShadow:'0 24px 70px rgba(0,0,0,.35)',padding:'34px 30px 30px',fontFamily:"Georgia,'Times New Roman',serif",color:'#1a1a1a'}}>
   <button type="button" aria-label="Close" onClick={close} style={{position:'absolute',top:'12px',right:'14px',border:0,background:'transparent',fontSize:'22px',lineHeight:1,cursor:'pointer',color:'#999'}}>×</button>
   {done?<div style={{textAlign:'center'}}>
    <div style={{fontSize:'12px',letterSpacing:'3px',textTransform:'uppercase',color:'#999'}}>Mysterious Archive</div>
    <h2 style={{fontSize:'23px',margin:'14px 0 6px',fontWeight:400}}>Your code is ready</h2>
    <p style={{fontSize:'15px',color:'#555',margin:'0 0 18px'}}>{done.percent}% off your first piece.</p>
    <div style={{display:'inline-block',padding:'12px 22px',border:'1.5px dashed #1a1a1a',borderRadius:'8px',fontSize:'22px',letterSpacing:'3px',fontWeight:700}}>{done.code}</div>
    <p style={{fontSize:'13px',color:'#999',margin:'18px 0 0'}}>Enter it at checkout.</p>
    <button type="button" onClick={close} style={{marginTop:'22px',width:'100%',height:'46px',border:0,borderRadius:'8px',background:'#1a1a1a',color:'#fff',fontSize:'15px',letterSpacing:'2px',textTransform:'uppercase',cursor:'pointer'}}>Start exploring</button>
   </div>:<form onSubmit={submit}>
    <div style={{textAlign:'center',marginBottom:'20px'}}>
     <div style={{fontSize:'12px',letterSpacing:'3px',textTransform:'uppercase',color:'#999'}}>Mysterious Archive</div>
     <h2 style={{fontSize:'25px',margin:'14px 0 6px',fontWeight:400}}>{percent}% off your first piece</h2>
     <p style={{fontSize:'15px',color:'#555',margin:0}}>Join the collection. We will send you your code.</p>
    </div>
    <input type="email" name="email" placeholder="Email address" value={email} onChange={e=>setEmail(e.target.value)} autoComplete="email" style={{width:'100%',height:'46px',padding:'0 14px',marginBottom:'10px',border:'1px solid #d6d2ca',borderRadius:'8px',fontSize:'15px',fontFamily:'inherit',boxSizing:'border-box'}}/>
    <div style={{textAlign:'center',fontSize:'12px',letterSpacing:'2px',color:'#bbb',margin:'2px 0 10px'}}>OR</div>
    <input type="tel" name="phone" placeholder="Phone number" value={phone} onChange={e=>setPhone(e.target.value)} autoComplete="tel" style={{width:'100%',height:'46px',padding:'0 14px',marginBottom:'14px',border:'1px solid #d6d2ca',borderRadius:'8px',fontSize:'15px',fontFamily:'inherit',boxSizing:'border-box'}}/>
    {err?<p style={{color:'#b23',fontSize:'13px',margin:'0 0 12px',textAlign:'center'}}>{err}</p>:null}
    <button type="submit" disabled={busy} style={{width:'100%',height:'48px',border:0,borderRadius:'8px',background:'#1a1a1a',color:'#fff',fontSize:'15px',letterSpacing:'2px',textTransform:'uppercase',cursor:busy?'default':'pointer',opacity:busy?.6:1}}>{busy?'…':'Get my code'}</button>
    <p style={{fontSize:'11px',color:'#aaa',textAlign:'center',margin:'14px 0 0',lineHeight:1.5}}>One code per customer. Unsubscribe anytime.</p>
   </form>}
  </div>
 </div>;
}
