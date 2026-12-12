import MathText from '../components/MathText';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import client from '../api/client';
import GuestNotice from '../components/GuestNotice';
import { useAuthStore } from '../store/authStore';
import QuestionContent, { matchingChoice } from '../components/QuestionContent';
import PrivateImage from '../components/PrivateImage';
import './arc-ui.css';
import './arc-bridge.css';

type Q = {number:number;text:string;options:Record<string,string>;image_url?:string;answer?:string};
type Room = {code:string;title:string;status:string;mode:string;duration:number;deadline:number|null;server_now:number;keyed:boolean;me:string;players:{alias:string;ready:boolean;submitted:boolean}[];questions:Q[];answers:Record<string,{label:string|null;version:number}>;reason?:string;outcome?:string;scores?:{alias:string;score:number|null;answered:number}[]};
export default function Battle(){
 const {code}=useParams(); const navigate=useNavigate();
 const token=useAuthStore(s=>s.token); const guest=!token;
 const [room,setRoom]=useState<Room|null>(null),[papers,setPapers]=useState<any[]>([]),[paper,setPaper]=useState(''),[duration,setDuration]=useState('10'),[joinCode,setJoinCode]=useState(''),[share,setShare]=useState(false),[error,setError]=useState(''),[busy,setBusy]=useState(false),[tick,setTick]=useState(0),[loaded,setLoaded]=useState<Record<number,boolean>>({});
 const clock=useRef({server:0,local:0}); const versions=useRef<Record<string,number>>({}); const sequence=useRef(0); const applied=useRef(0);
 const apply=(data:Room,request:number)=>{if(request<applied.current)return;applied.current=request;setRoom(data);clock.current={server:data.server_now,local:performance.now()};for(const [n,a] of Object.entries(data.answers)) versions.current[n]=Math.max(versions.current[n]||0,a.version);};
 const request=async(path:string,method='post',data?:any)=>{setError('');setBusy(true);const seq=++sequence.current;try{const res=await client.request({url:'/api/battles'+path,method,data}); if(res.data.code){apply(res.data,seq); if(!code)navigate('/battle/'+res.data.code);}return res.data;}catch(e:any){setError(e.response?.data?.detail||'Connection lost. Only server-confirmed answers are saved. Reconnect and retry.');}finally{setBusy(false);}};
 useEffect(()=>{if(guest){setPapers([]);setRoom(null);return;}if(!code){client.get('/api/papers/').then(r=>setPapers(r.data.filter((p:any)=>p.status==='ready'))).catch(()=>setError('Could not load your papers.'));setRoom(null);return;}setLoaded({});let active=true;const poll=()=>{const seq=++sequence.current;client.get('/api/battles/rooms/'+code).then(({data})=>{if(active){apply(data,seq);setError('');}}).catch(e=>{if(active)setError(e.response?.data?.detail||'Connection lost. Timer continues; reconnect to resume.');});};poll();const id=setInterval(poll,2000);return()=>{active=false;clearInterval(id);};},[code,guest]);
 useEffect(()=>{const id=setInterval(()=>setTick(t=>t+1),250);return()=>clearInterval(id);},[]);
 const serverTime=clock.current.server+(performance.now()-clock.current.local)/1000;
 const remaining=room?.deadline?Math.max(0,Math.ceil(room.deadline-serverTime)):room?.duration||0;
 const me=room?.players.find(p=>p.alias===room.me);const active=room?.status==='active';
 const select=async(q:Q,label:string|null)=>{const version=Math.max(versions.current[q.number]||0,room?.answers[q.number]?.version||0)+1;versions.current[q.number]=version;await request('/rooms/'+code+'/answer','put',{number:q.number,label,version});};
 return <main className="battle-page ui-page page-frame arc-page">
 {guest&&<GuestNotice what="create or join a battle" />}
 <header className="ui-head">
  <div>
   <p className="ui-eyebrow">FRIEND PRACTICE</p>
   <h1>1 vs 1 Mock Battle</h1>
   <p className="ui-sub">Take the same paper as a friend, or join a room with their code.</p>
  </div>
  <Link to="/dashboard" className="ui-btn-ghost">My papers</Link>
 </header>
 <aside className="ui-note">
  <span className="ui-note-dot" aria-hidden="true"/>
  <p><strong>Local test build.</strong> Temporary storage; a server restart cancels open matches.</p>
  <details><summary>Rules</summary><p>Correct +1, wrong/skip 0, equal score is a draw. Friend uploads are casual practice, not cheat-proof. Original source images may contain ticks or printed answers.</p></details>
 </aside>
 {error&&<p role="alert" className="ui-alert">{error}</p>}
 {!code&&<div className="ui-columns">
  <section>
   <h2 className="ui-group-label">Start a battle</h2>
   <div className="ui-card">
    <header><h3>Create friend room</h3></header>
    <div className="ui-field"><label htmlFor="battle-paper">Your paper</label><select id="battle-paper" className="ui-input" value={paper} onChange={e=>setPaper(e.target.value)}><option value="">Choose a ready paper</option>{papers.map(p=><option value={p.id} key={p.id}>{p.title}</option>)}</select></div>
    <div className="ui-field"><label htmlFor="battle-duration">Duration if paper has no time (minutes)</label><input id="battle-duration" className="ui-input" type="number" min="1" max="360" value={duration} onChange={e=>setDuration(e.target.value)}/></div>
    <label className="ui-check"><input type="checkbox" checked={share} onChange={e=>setShare(e.target.checked)}/><span>I may share this paper with my invited opponent. Share only this battle snapshot, not my library. Images may reveal printed answers.</span></label>
    <div className="ui-actions">
     <button className="ui-btn" disabled={busy||guest||!paper||!share||!Number.isFinite(+duration)||+duration<1||+duration>360} onClick={()=>request('/rooms','post',{paper_id:+paper,duration_seconds:Math.round(+duration*60),share_confirmed:share})}>Create room</button>
     <button className="ui-btn-ghost" disabled={busy||guest} onClick={()=>request('/rooms','post',{synthetic:true})}>Try synthetic friend room (2 min)</button>
    </div>
   </div>
  </section>
  <section>
   <h2 className="ui-group-label">Join a battle</h2>
   <div className="ui-card">
    <header><h3>Join a friend</h3></header>
    <div className="ui-field"><label htmlFor="battle-code">Room code</label><input id="battle-code" aria-label="Room code" placeholder="Room code" maxLength={12} className="ui-input" value={joinCode} onChange={e=>setJoinCode(e.target.value.toUpperCase().replace(/[^A-F0-9]/g,''))}/></div>
    <div className="ui-actions"><button className="ui-btn" disabled={busy||guest||joinCode.length!==12} onClick={()=>request('/rooms/'+joinCode+'/join')}>Join room</button></div>
   </div>
   <div className="ui-card">
    <header><h3>Find opponent - synthetic test pool</h3></header>
    <p className="ui-help">Real online players only. Four synthetic questions, mixed A-D/A-E, 2 minutes. Not previous-year exam content. No opponent online means waiting, not a bot.</p>
    <div className="ui-actions"><button className="ui-btn-ghost" disabled={busy||guest} onClick={()=>request('/queue')}>Find opponent</button></div>
   </div>
  </section>
 </div>}
 {room&&<>
 <section className="ui-card">
  <p className="ui-room-code">Room {room.code}</p>
  <h2>{room.title}</h2>
  <p className="ui-room-line">You: {room.me}. {room.mode==='synthetic_queue'?'Synthetic stranger test':'Friend practice'}.</p>
  <p className="ui-room-line"><strong>{room.status==='waiting'?'Waiting room':room.status==='active'?'Battle active':room.status==='finished'?'Battle finished':'Battle cancelled'}</strong></p>
  <p className="ui-room-line">{room.keyed?'Key available: +1 / 0 / 0.':'No complete verified key: unscored practice, no winner.'}</p>
  {room.players.map(p=><p key={p.alias} className="ui-room-line">{p.alias}: {p.submitted?'Submitted':p.ready?'Ready':'Not ready'}</p>)}
  {room.status==='waiting'&&<><p className="ui-room-line">Both must be ready. Duration {room.duration/60} min. Room expires after 30 minutes.</p><div className="ui-actions"><button className="ui-btn" disabled={busy||me?.ready} onClick={()=>request('/rooms/'+code+'/ready')}>{me?.ready?'Ready - waiting for opponent':'I am ready'}</button><button className="ui-btn-ghost" disabled={busy} onClick={async()=>{if(room.mode==='synthetic_queue')await request('/queue','delete');else await request('/rooms/'+code+'/leave');navigate('/battle');}}>Cancel / leave</button></div></>}
  {active&&<><p role="timer" className="ui-timer">{Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')}</p><p className="ui-room-line">Server timer continues if disconnected. Only saved answers count. Answers and final results stay hidden until the battle ends.</p>{me?.submitted?<p className="ui-room-line">Submitted. Waiting for the opponent or deadline.</p>:<div className="ui-actions"><button className="ui-btn" disabled={busy||remaining===0} onClick={()=>{if(window.confirm('Submit saved answers? You cannot change them afterward.'))request('/rooms/'+code+'/submit');}}>Submit saved answers</button></div>}</>}
  {room.status==='cancelled'&&<p className="ui-room-line">{room.reason}</p>}
  {room.status==='finished'&&<><h3>{room.outcome}</h3>{room.scores?.map(s=><p key={s.alias} className="ui-room-line">{s.alias}: {s.score===null?'Unscored':s.score+' / '+room.questions.length} ({s.answered} answered)</p>)}</>}
  {['cancelled','finished'].includes(room.status)&&<div className="ui-actions"><button className="ui-btn-ghost" onClick={()=>navigate('/battle')}>Back to battle lobby</button></div>}
 </section>
 {room.questions.map(q=><section key={q.number} className="ui-card"><div className="ui-question"><span className="ui-room-code">Question {q.number}</span><QuestionContent text={q.text} /></div>{q.image_url&&!q.text.startsWith('[missing-stimulus]')&&<PrivateImage src={q.image_url} alt={'Original question '+q.number} className="w-full h-auto" onLoad={()=>setLoaded(v=>({...v,[q.number]:true}))}/>}
 {!q.text.startsWith('[missing-stimulus]')&&<div>{Object.entries(q.options).map(([label,text])=><button key={label} disabled={!active||me?.submitted||busy||remaining===0||!!q.image_url&&!loaded[q.number]} aria-pressed={room.answers[q.number]?.label===label} className="ui-option" onClick={()=>select(q,label)}>{label}. <MathText text={matchingChoice(q.text,text)} />{room.status==='finished'&&q.answer===label?' (correct)':''}</button>)}</div>}
 {active&&!me?.submitted&&<button className="ui-text" disabled={busy||remaining===0} onClick={()=>select(q,null)}>Clear answer</button>}
 <p className="ui-room-line">Saved answer: {room.answers[q.number]?.label||'None'}{room.answers[q.number]?' (server confirmed)':''}</p></section>)}
 </>}
 </main>;
}
