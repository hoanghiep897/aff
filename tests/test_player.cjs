const assert=require("node:assert/strict");
const {embedUrl}=require("../static/player.js");
assert.equal(embedUrl({source:"bilibili",url:"https://www.bilibili.com/video/BV1rgcgzJEm7/"}),"https://player.bilibili.com/player.html?bvid=BV1rgcgzJEm7&p=1&autoplay=0&danmaku=0");
assert.equal(embedUrl({source:"bilibili",url:"https://www.bilibili.com/video/av123456/?p=3"}),"https://player.bilibili.com/player.html?aid=123456&p=3&autoplay=0&danmaku=0");
for(const url of ["https://www.youtube.com/watch?v=abcdefghijk","https://www.youtube.com/shorts/abcdefghijk","https://youtu.be/abcdefghijk"]){
  assert.equal(embedUrl({source:"youtube",url}),"https://www.youtube.com/embed/abcdefghijk?autoplay=0&playsinline=1");
}
for(const item of [
  {source:"bilibili",url:"https://bilibili.com.evil.test/video/BV1rgcgzJEm7/"},
  {source:"bilibili",url:"https://www.bilibili.com/video/BV1rgcgzJEm7/extra"},
  {source:"youtube",url:"https://www.youtube.com/watch?v=abcdefghijk%26evil=x"},
  {source:"youtube",url:"javascript:alert(1)"},
  {source:"youtube",url:"https://www.youtube.com:8080/watch?v=abcdefghijk"},
  {source:"youtube",url:"https://user@www.youtube.com/watch?v=abcdefghijk"},
  {source:"xhs",url:"https://www.xiaohongshu.com/explore/abc"},
  {source:"bilibili",kind:"unverified_post",url:"https://www.bilibili.com/video/BV1rgcgzJEm7/"}
])assert.equal(embedUrl(item),null);
console.log("Player URL tests passed.");
