// Local demo portfolio. Prices are illustrative PLN values, not market quotes.
const catalog=Object.freeze([{id:'NVDA',name:'NVIDIA',price:520},{id:'SPY',name:'S&P 500 ETF',price:2300},{id:'GLD',name:'Gold ETF',price:980},{id:'BTC',name:'Bitcoin',price:380000},{id:'VWCE',name:'Vanguard All-World ETF',price:560},{id:'AAPL',name:'Apple',price:890}]);
const portfolioKey='clarity.demo.positions.v1';
function readPositions(){try{const p=JSON.parse(localStorage.getItem(portfolioKey)||'[]');return Array.isArray(p)?p.filter(x=>catalog.some(a=>a.id===x.id)&&Number.isFinite(x.quantity)&&x.quantity>0):[]}catch{return []}}
let positions=readPositions();
function savePositions(next){try{localStorage.setItem(portfolioKey,JSON.stringify(next));positions=next;return true}catch{return false}}
function addPosition(id,quantity){if(!catalog.some(a=>a.id===id)||!Number.isFinite(quantity)||quantity<=0)return false;const existing=positions.find(p=>p.id===id);const total=(existing?.quantity||0)+quantity;if(!Number.isFinite(total)||total>1e9)return false;return savePositions(existing?positions.map(p=>p.id===id?{id,quantity:total}:p):[...positions,{id,quantity}])}
function removePosition(id){return savePositions(positions.filter(p=>p.id!==id))}
function positionValue(p){return catalog.find(a=>a.id===p.id).price*p.quantity}
function portfolioTotal(){return positions.reduce((sum,p)=>sum+positionValue(p),0)}
const pln=n=>new Intl.NumberFormat('pl-PL',{style:'currency',currency:'PLN'}).format(n);
