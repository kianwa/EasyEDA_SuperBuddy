// Run the actual extension entry in an isolated, instrumented host double.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const base = process.argv[2] || path.join(__dirname, '..', 'connector');
const manifest = JSON.parse(fs.readFileSync(path.join(base, 'extension.json')));
const src = fs.readFileSync(path.join(base, process.argv[2] ? manifest.entry+'.js' : 'index.js'), 'utf8');
const nets = ['VLOAD', 'PGND', 'PWM', 'TACH'];
const target = {uuid:'board', tabId:'tab', parentProjectUuid:'project', documentType:3};
let accepted = true, drift = false, checks = 0, received;
const files = [], messages = [], timers = new Map();
const net = {getAllNetsName: async () => nets};
const parts = {getAllPrimitiveId: async () => ['J1','J2','J3']};
const drc = {check: async (...args) => {
  assert.deepEqual(args,[true,false,false]); checks++;
  if (drift) target.tabId = 'other';
  return false;
}};
const eda = {
  sys_Timer: {
    setTimeoutTimer(id,ms,cb) { timers.set(id,cb); return true; },
    clearTimeoutTimer(id) { return timers.delete(id); }
  },
  sys_Dialog: {
    showInformationMessage: text => messages.push(text),
    showConfirmationMessage: (...args) => args.at(-1)(accepted),
    showInputDialog: (...args) => args.at(-1)('01348952')
  },
  sys_Environment:{getEditorCurrentVersion: ()=>'4.1.140',isEditorCurrentVersionGreaterThanOrEqual:()=>false},
  dmt_SelectControl:{getCurrentDocumentInfo:async ()=>target},
  dmt_Project:{getCurrentProjectInfo:async ()=>({uuid:'project'})},
  pcb_PrimitiveComponent:parts, sch_PrimitiveComponent:parts, pcb_Net:net,
  sch_Netlist:{getNetlist:async()=>JSON.stringify({projectId:'project',
    components:{C1:{pinInfoMap:{1:{net:'3V3'},2:{net:'GND'}}},R1:{pinInfoMap:{1:{net:'GND'},2:{net:'private'}}}}})},
  pcb_PrimitiveLine:{getAll: async n => [{getState_LineWidth:()=>82,getState_Net:()=>n}]},
  pcb_PrimitiveVia:{getAll: async ()=>[]},
  pcb_Drc:drc, sch_Drc:drc,
  sys_FileSystem:{saveFile:async file=>files.push(JSON.parse(await file.text()))},
  sys_WebSocket:{
    register(id,url,callback,connected) {
      assert.equal(url,'ws://127.0.0.1:49683/superbuddy');
      this.receive = obj => callback({data:JSON.stringify(obj)}); connected();
    },
    send(id,raw) {
      const data = JSON.parse(raw);
      if (data.type==='pair') {
        assert.equal(data.code,'01348952');
        this.receive({type:'match',project:'project',doc:'board',kind:'sch'});
      } else {
        received=data; this.receive({type:'received'});
      }
    }, close(){}
  }
};
const api = vm.runInNewContext(src+'\nedaEsbuildExportName', {eda,Blob});
(async () => {
  for (const menu of Object.values(manifest.headerMenus).flat())
    for (const item of menu.menuItems) assert.equal(typeof api[item.registerFn],'function');
  accepted=false; await api.link(); assert.equal(checks,0);
  accepted=true; await api.snapshot(); assert.equal(files[0].drc,false);
  assert.equal(files[0].paths[1].min_mil,82);
  nets.push('PGND'); await api.snapshot(); nets.pop();
  assert.equal(files.length,1); assert.match(messages.at(-1),/重复/);
  drift=true; await api.snapshot(); assert.equal(files.length,1);
  assert.match(messages.at(-1),/切换/);
  drift=false; target.documentType=1; await api.link();
  assert.equal(received.target.kind,'sch'); assert.deepEqual(received.paths,[]);
  assert.equal(received.nets,3); assert.deepEqual(received.known,['GND','3V3']);
  assert.ok(!JSON.stringify(received).includes('private'));
  assert.equal(timers.size,0); assert.equal(checks,3);
  console.log('connector: manifest, cancel, DRC=false, duplicate nets, drift, pairing and SCH OK (mock only)');
})().catch(e=>{console.error(e);process.exitCode=1;});
