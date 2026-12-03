// Mixing-time measurement for the Monte-Carlo checks in checks/verify_all.js.
//
// Why: every block in verify_all.js runs S reflection steps and then takes ONE
// snapshot of the population. S is burn-in: it only has to make the initial
// condition irrelevant. The snapshot after burn-in is a sample from the
// stationary law, so S does not change the estimator variance -- N does.
//
// This prints (a) the integrated autocorrelation time tau of one coordinate
// (2000 steps is 11*tau for the slowest process here), and (b) the transient
// of mean(|x|^2/d) over 400 independent chains: it is flat (within the
// Monte-Carlo error) by step 200-400. Measured 2026-12-03, see
// docs/CLAIMS-PROFILE.md.
//
// Usage: node tools/claims_mixing.js
const SEED = 12345;
let _s = SEED >>> 0;
function rand(){ _s=(_s+0x6d2b79f5)>>>0; let t=_s; t=Math.imul(t^(t>>>15),t|1); t^=t+Math.imul(t^(t>>>7),t|61); return ((t^(t>>>14))>>>0)/4294967296; }
function gauss(){ let u=0,v=0; while(!u)u=rand(); while(!v)v=rand(); return Math.sqrt(-2*Math.log(u))*Math.cos(6.283185307*v); }
const B=3, Q=4*B;
const fold=v=>B-Math.abs((((v+B)%Q+Q)%Q)-2*B);

function acfTau(step, dim, T=200000, maxlag=1000){
  const x=new Float64Array(dim);
  for(let k=0;k<dim;k++) x[k]=gauss()*1.7;
  for(let s=0;s<5000;s++) step(x);
  const series=new Float64Array(T);
  for(let s=0;s<T;s++){ step(x); series[s]=x[0]; }
  let m=0; for(let s=0;s<T;s++) m+=series[s]; m/=T;
  let v=0; for(let s=0;s<T;s++){ const d=series[s]-m; v+=d*d; } v/=T;
  let tau=1;
  for(let lag=1;lag<maxlag;lag++){
    let c=0; for(let s=0;s+lag<T;s++) c+=(series[s]-m)*(series[s+lag]-m);
    c/=(T-lag); const rho=c/v;
    if(rho<=0) break;
    tau+=2*rho;
  }
  return {tau, sd:Math.sqrt(v)};
}
const boxStep=d=>x=>{ for(let k=0;k<d;k++) x[k]=fold(x[k]+0.3*gauss()); };
const ballStep=d=>x=>{ for(let k=0;k<d;k++) x[k]+=0.3*gauss(); let r=0; for(let k=0;k<d;k++) r+=x[k]*x[k]; r=Math.sqrt(r); if(r>B){const sc=(2*B-r)/r; for(let k=0;k<d;k++) x[k]*=sc;} };

console.log('=== integrated autocorrelation time (steps) ===');
const cfgs=[{name:'box d=1',step:boxStep(1),d:1},{name:'box d=8',step:boxStep(8),d:8},
            {name:'ball d=1',step:ballStep(1),d:1},{name:'ball d=8',step:ballStep(8),d:8}];
for(const c of cfgs){ const {tau,sd}=acfTau(c.step,c.d); console.log(c.name.padEnd(9), 'tau='+tau.toFixed(1), 'sd='+sd.toFixed(3)); }

console.log('=== transient mean(|x|^2/d), M=400 independent chains ===');
const marks=[0,50,200,400,2000,6000];
for(const c of cfgs){
  const chains=[]; for(let m=0;m<400;m++){ const x=new Float64Array(c.d); for(let k=0;k<c.d;k++) x[k]=gauss()*0.5; chains.push(x); }
  const val=()=>{ let t=0; for(const x of chains){ let r=0; for(let k=0;k<c.d;k++) r+=x[k]*x[k]; t+=r/c.d; } return t/chains.length; };
  const out=[]; out[0]=val().toFixed(3);
  for(let s=1;s<=6000;s++){ for(const x of chains) c.step(x); if(marks.includes(s)) out[s]=val().toFixed(3); }
  console.log(c.name.padEnd(9), marks.map(s=>s+':'+out[s]).join(' '));
}
