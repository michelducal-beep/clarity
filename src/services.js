// Integration boundary: replace demo adapters with authenticated FastAPI calls.
// Never put provider credentials in this public client.
const service={portfolio:async()=>({value:124580,score:72,volatility:14.8,source:'demo'}),events:async()=>[],risk:async()=>null,search:async()=>[],simulate:async()=>null,future:async()=>null,notifications:async()=>[]};
