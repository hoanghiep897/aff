"use strict";
// Build iframe URLs only from known public post identifiers.
// The official player, not AFF, handles availability, playback and permissions.
(function(root) {
  const BILI_ID=/^BV[A-Za-z0-9]{10}$/;
  const YT_ID=/^[A-Za-z0-9_-]{11}$/;
  function embedUrl(item) {
    if (!item || item.kind==="unverified_post" || typeof item.url!=="string") return null;
    let source;
    try { source=new URL(item.url); } catch { return null; }
    if(source.protocol!=="https:" || source.username || source.password || source.port) return null;
    const host=source.hostname;
    if(item.source==="bilibili" && ["www.bilibili.com","bilibili.com","m.bilibili.com"].includes(host)){
      const id=source.pathname.match(/^\/video\/(BV[A-Za-z0-9]{10}|av\d+)\/?$/)?.[1];
      if(!id)return null;
      const player=new URL("https://player.bilibili.com/player.html");
      if(BILI_ID.test(id))player.searchParams.set("bvid",id);
      else player.searchParams.set("aid",id.slice(2));
      const p=source.searchParams.get("p");
      player.searchParams.set("p",p&&/^[1-9]\d{0,3}$/.test(p)?p:"1");
      player.searchParams.set("autoplay","0");
      player.searchParams.set("danmaku","0");
      return player.href;
    }
    if(item.source==="youtube" && ["www.youtube.com","youtube.com","m.youtube.com","youtu.be"].includes(host)){
      const id=host==="youtu.be"?source.pathname.match(/^\/([A-Za-z0-9_-]{11})\/?$/)?.[1]:
        source.pathname==="/watch"?source.searchParams.get("v"):
        source.pathname.match(/^\/(?:shorts|live|embed)\/([A-Za-z0-9_-]{11})\/?$/)?.[1];
      if(!id || !YT_ID.test(id)) return null;
      return "https://www.youtube.com/embed/"+id+"?autoplay=0&playsinline=1";
    }
    return null;
  }
  if(typeof module!=="undefined" && module.exports)module.exports={embedUrl};
  else root.AffPlayer={embedUrl};
})(globalThis);
