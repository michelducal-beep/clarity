const assets = {NVDA:"NVDA",AAPL:"AAPL",BTC:"bitcoin"};
const missing = error => ({price_usd:null,status:"missing",error});
async function json(url) {
 const response=await fetch(url,{signal:AbortSignal.timeout(8000),headers:{"Accept":"application/json"}});
 if(!response.ok)throw Error("provider_unavailable");
 return response.json();
}
function quote(price,seconds,source,market){
 const p=Number(price), t=Number(seconds), age=Date.now()/1000-t;
 if(!Number.isFinite(p)||p<=0||!Number.isFinite(t)||t<=0||age< -300)throw Error("invalid_response");
 return {price_usd:p,observed_at:new Date(t*1000).toISOString(),source,market,status:age>(market==="continuous"?900:market==="closed"?345600:1800)?"stale":"success"};
}
async function load(id){
 try {
  if(id==="BTC"){
   const data=await json("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd&include_last_updated_at=true");
   return quote(data.bitcoin.usd,data.bitcoin.last_updated_at,"CoinGecko","continuous");
  }
  if(process.env.TWELVE_DATA_API_KEY){
   try {
    const row=await json("https://api.twelvedata.com/quote?"+new URLSearchParams({symbol:id,exchange:"NASDAQ",apikey:process.env.TWELVE_DATA_API_KEY}));
    if(row.symbol!==id||row.currency!=="USD")throw Error("invalid_identity");
    return quote(row.close,row.last_quote_at||row.timestamp,"Twelve Data",row.is_market_open===false?"closed":"open");
   } catch {}
  }
  if(process.env.EODHD_API_KEY){
   const row=await json("https://eodhd.com/api/real-time/"+id+".US?"+new URLSearchParams({api_token:process.env.EODHD_API_KEY,fmt:"json"}));
   if(row.code!==id+".US")throw Error("invalid_identity");
   return {...quote(row.close,row.timestamp,"EODHD","unknown"),status:"stale"};
  }
  return missing("provider_not_configured");
 }catch{return missing("provider_unavailable");}
}
async function history(id,days){
 if(id==="BTC"){
 const row=await json("https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?vs_currency=usd&days="+days);
 return row.prices.map(([t,p])=>({at:new Date(t).toISOString(),price:Number(p)})).filter(x=>Number.isFinite(x.price)&&x.price>0);
 }
 if(!process.env.TWELVE_DATA_API_KEY)throw Error("provider_not_configured");
 const row=await json("https://api.twelvedata.com/time_series?"+new URLSearchParams({symbol:id,exchange:"NASDAQ",interval:"1day",outputsize:String(days),apikey:process.env.TWELVE_DATA_API_KEY}));
 if(row.meta?.symbol!==id||row.meta?.currency!=="USD")throw Error("invalid_identity");
 return row.values.map(x=>({at:x.datetime,price:Number(x.close)})).filter(x=>Number.isFinite(x.price)&&x.price>0).reverse();
}
module.exports=async function(req,res){
 if(req.method!=="GET")return res.status(405).end();
 if(req.query.history){
 const id=String(req.query.history),days=Number(req.query.days||365);
 if(!Object.hasOwn(assets,id)||![30,90,180,365].includes(days))return res.status(400).json({error:"invalid_history"});
 try{const points=await history(id,days);res.setHeader("Cache-Control","public, s-maxage=1800");return res.json({points,source:id==="BTC"?"CoinGecko":"Twelve Data"});}catch{return res.status(503).json({error:"history_unavailable"});}
 }
 const ids=String(req.query.ids||"").split(",").filter(Boolean);
 if(!ids.length||ids.length>50)return res.status(400).json({error:"invalid_ids"});
 const unique=[...new Set(ids)];
 const quotes=Object.fromEntries(await Promise.all(unique.map(async id=>[id,Object.hasOwn(assets,id)?await load(id):missing("unsupported_asset")])));
 res.setHeader("Cache-Control","public, s-maxage=300, stale-while-revalidate=60");
 return res.status(200).json({quotes});
};
