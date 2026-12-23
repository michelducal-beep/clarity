// Each observation is ranked only against the 252 windows that precede it.
export function pressure(returns) {
  if (returns.length < 273 || !returns.every(x => Number.isFinite(x) && x >= -1)) return [];
  const windows = returns.slice(20).map((_,i) => {
    const sample = returns.slice(i,i+21);
    const loss = sample.map(x=>Math.min(x,0));
    return {
      downside: Math.sqrt(loss.reduce((s,x)=>s+x*x,0)/21),
      decline: loss.filter(x=>x<0).length,
      change: sample.reduce((v,r)=>v*(1+r),1)-1
    };
  });
  return windows.slice(252).map((row,i)=>{
    const below = windows.slice(i,i+252).filter(v=>v.downside < row.downside).length;
    return {...row, rank:100*below/252};
  });
}
