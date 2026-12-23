// The vertical highlights videos made so far (.github/workflows/make-video.yml keeps them with the "videos" release).
// flightVideos() gives {flight file name: download address}; asked once per page, and kept for ten minutes between pages.
window.flightVideos=()=>window.flightVideos.once??=(async()=>{
  try{const c=JSON.parse(sessionStorage.getItem('videos')||'null');if(c&&Date.now()-c.t<6e5)return c.v}catch(e){}
  try{
    const r=await fetch('https://api.github.com/repos/rostape1/BOE-flight-test-tracker/releases/tags/videos');if(!r.ok)return {};
    const v=Object.fromEntries(((await r.json()).assets||[]).filter(a=>/^[\w.-]+\.mp4$/.test(a.name)&&a.browser_download_url.startsWith('https://github.com/')).map(a=>[a.name.replace('.mp4','.json.gz'),a.browser_download_url]));
    try{sessionStorage.setItem('videos',JSON.stringify({t:Date.now(),v}))}catch(e){}
    return v;
  }catch(e){return {}}
})();
