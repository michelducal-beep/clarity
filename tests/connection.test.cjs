const {test}=require("node:test");
const assert=require("node:assert/strict");
test("private server handshake precedes credentials, redirects forbidden",async()=>{
 const api=await import("../src/services.js");
 global.location={hostname:"preview.vercel.app",origin:"https://preview.vercel.app"};
 const calls=[];
 let version=2;
 global.fetch=async (url,options)=>{
   calls.push({url,options});
   return {ok:true,status:200,json:async()=>({api_version:version})};
 };
 const host="https://device.network.ts.net";
 for(const value of ["http://device.network.ts.net",host+"/path",host+".invalid",host+"@example.org","https://user@device.network.ts.net","https://example.org"]){
  await assert.rejects(api.connect(value,"secret"));
 }
 api.authenticate("secret");
 await assert.rejects(api.api("status"));
 assert.equal(calls.length,0);
 await assert.rejects(api.connect(host,"secret"));
 assert.equal(api.token,"");
 version=1;
 await api.connect(host,"secret");
 await api.api("live/portfolio");
 assert.equal(calls.length,3);
 assert.equal(calls[1].options.headers,undefined);
 assert.equal(calls[2].url,host+"/live/portfolio");
 assert.equal(calls[2].options.headers.Authorization,"Bearer secret");
 assert.ok(calls.every(c=>c.options.redirect==="error"&&c.options.credentials==="omit"));
});

test("unconnected public preview refuses private payloads without a token",async()=>{
 const api=await import("../src/services.js");
 global.location={hostname:"preview.vercel.app",origin:"https://preview.vercel.app"};
 let calls=0;
 global.fetch=async()=>{calls++;throw Error("unexpected network");};
 await assert.rejects(api.connect("https://invalid.example",""));
 await assert.rejects(api.api("live/chat",{visible_positions:{NVDA:100}}));
 await assert.rejects(api.api("risk/advanced",{weights:[.5,.5]}));
 await assert.rejects(api.api("live/dashboard-quotes?ids=NVDA"));
 assert.equal(calls,0);
});
