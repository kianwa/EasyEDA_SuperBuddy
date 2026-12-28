// EasyEDA Pro extension IIFE. The optional connector has no write or command dispatcher.
var edaEsbuildExportName = (() => {
  const title = 'EasyEDA_SuperBuddy';
  const socket = 'superbuddy-evidence-v1';
  // Only common rail names may leave the editor, never custom net names.
  const rails = ['VLOAD', 'PGND', 'GND', 'AGND', 'DGND', 'VCC', 'VDD', 'VBUS', 'VIN', 'VOUT',
    '1V8', '3V3', '3.3V', '5V', '12V', '24V', '+3V3', '+5V', '+12V', '+24V'];
  let busy = false;
  const tell = text => eda.sys_Dialog.showInformationMessage(text, title);
  const check = (ok, why) => { if (!ok) throw new Error(why); };
  function promptUser(show) {
    return new Promise((resolve, reject) => {
      const id = socket + '-dialog';
      check(eda.sys_Timer.setTimeoutTimer(id, 60000, () => resolve(null)), '无法设置超时。');
      try {
        show(answer => { eda.sys_Timer.clearTimeoutTimer(id); resolve(answer); });
      } catch (e) { eda.sys_Timer.clearTimeoutTimer(id); reject(e); }
    });
  }
  const confirm = text => promptUser(done =>
    eda.sys_Dialog.showConfirmationMessage(text, title, '仅限本次', '取消', done));

  async function context() {
    const version = eda.sys_Environment.getEditorCurrentVersion(true);
    const match = /^4\.(\d+)\.(\d+)$/.exec(version);
    check(match && (+match[1] > 1 || (+match[1] === 1 && +match[2] >= 60)),
      '需要嘉立创 EDA 专业版 V4.1.60 或更新的 V4。');
    const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
    const project = await eda.dmt_Project.getCurrentProjectInfo();
    check(doc && [1, 3].includes(doc.documentType) && doc.tabId && doc.uuid && project?.uuid &&
      doc.parentProjectUuid === project.uuid, '无法绑定当前工程、图页和标签。');
    return {version, project: project.uuid, doc: doc.uuid, tab: doc.tabId, kind: doc.documentType === 3 ? 'pcb' : 'sch'};
  }
  async function checkStable(before) {
    check(JSON.stringify(before) === JSON.stringify(await context()), '操作中切换了图页，请重查。');
  }
  async function summary(target) {
    await checkStable(target);
    const pcb = target.kind === 'pcb';
    const ids = pcb ? await eda.pcb_PrimitiveComponent.getAllPrimitiveId()
      : await eda.sch_PrimitiveComponent.getAllPrimitiveId('part');
    check(Array.isArray(ids) && ids.length && ids.every(id => typeof id === 'string' && id) &&
      new Set(ids).size === ids.length, '元件记录缺失或重复。');
    let all;
    if (pcb) all = await eda.pcb_Net.getAllNetsName();
    else {
      const netlist = JSON.parse(await eda.sch_Netlist.getNetlist('JLCEDA'));
      check(netlist.projectId === target.project && netlist.components, '网表不属于当前工程。');
      const names = new Set();
      for (const part of Object.values(netlist.components)) {
        for (const pin of Object.values(part.pinInfoMap)) {
          check(typeof pin.net === 'string', '引脚缺少网络字段。');
          if (pin.net) names.add(pin.net);
        }
      }
      all = [...names];
    }
    check(Array.isArray(all) && all.length && all.every(n => typeof n === 'string' && n.trim()) &&
      new Set(all).size === all.length, '网络名称缺失或重复。');
    const paths = [];
    if (pcb) {
      for (const net of rails.filter(n => all.includes(n))) {
        const lines = await eda.pcb_PrimitiveLine.getAll(net);
        const vias = await eda.pcb_PrimitiveVia.getAll(net);
        check(Array.isArray(lines) && Array.isArray(vias) && lines.length < 20000, '无法读取线路或过孔。');
        const widths = lines.map(l => l.getState_LineWidth());
        check(widths.every(w => Number.isFinite(w) && w > 0) &&
          lines.concat(vias).every(x => x.getState_Net() === net), '铜数据存在歧义。');
        paths.push({net, segments: lines.length, min_mil: widths.length ? Math.min(...widths) : null, vias: vias.length});
      }
    }
    await checkStable(target);
    return {ids: ids.slice().sort(), names: all.slice().sort(), paths};
  }
  async function observe(target) {
    const a = await summary(target);
    const drc = target.kind === 'pcb' ? eda.pcb_Drc : eda.sch_Drc;
    const result = await drc.check(true, false, false);
    check(typeof result === 'boolean', '宿主未返回明确检查结论。');
    check(JSON.stringify(a) === JSON.stringify(await summary(target)), '核对期间数据变化。');
    return {type: 'observation', status: 'HOLD', target, components: a.ids.length,
      nets: a.names.length, known: rails.filter(n => a.names.includes(n)), paths: a.paths, drc: result};
  }
  async function request(send) {
    if (busy) return tell('已有核对任务，请等待结束。');
    busy = true;
    try {
      const target = await context();
      const permission = await confirm(`仅核对当前 ${target.kind} 文档 ${target.doc}，运行原生规则检查。\n` +
        '含工程和文档标识、图页元件数、网络数、常见电源网的线宽和孔数。原理图网络按整份网表统计，不传完整网表。\n' +
        (send ? '用一次性配对码交给此电脑上正在等待的 Agent。' : '打开本地另存窗口。'));
      if (permission !== true) return;
      if (send) await exchange(target);
      else {
        const data = await observe(target);
        await eda.sys_FileSystem.saveFile(new Blob([JSON.stringify(data)], {type: 'application/json'}), 'SuperBuddy-HOLD.json');
      }
    } catch (e) { tell('HOLD · ' + (e?.message || '接口不可用或未授权。')); }
    finally { busy = false; }
  }
  async function exchange(target) {
    const code = await promptUser(resolve => eda.sys_Dialog.showInputDialog(
      '输入本机 Agent 显示的 8 位配对码', '', title, 'text', '', {}, resolve));
    if (!/^\d{8}$/.test(String(code))) throw new Error('已取消或配对码无效。');
    await new Promise((resolve, reject) => {
      let state = 'opening';
      function finish(err) {
        if (state === 'closed') return;
        state = 'closed';
        try { eda.sys_Timer.clearTimeoutTimer(socket); } catch {}
        try { eda.sys_WebSocket.close(socket); } catch {}
        if (err) reject(err);
        else { tell('本机 Agent 已收到摘要，仍需核对原始设计和工厂证据。'); resolve(); }
      }
      const transmit = data => eda.sys_WebSocket.send(socket, JSON.stringify(data));
      try {
        check(eda.sys_Timer.setTimeoutTimer(socket, 90000, () => finish(new Error('配对或检查超时。'))), '无法设置超时。');
        eda.sys_WebSocket.register(socket, 'ws://127.0.0.1:49683/superbuddy', async event => {
          try {
            const msg = JSON.parse(event.data);
            if (state === 'sent' && msg.type === 'received') return finish();
            check(state === 'waiting' && msg.type === 'match' && msg.project === target.project &&
              msg.doc === target.doc && msg.kind === target.kind, '本机 Agent 目标不一致。');
            state = 'reading';
            const data = await observe(target);
            if (state !== 'reading') return;
            state = 'sent';
            transmit(data);
          } catch (e) { finish(e); }
        }, () => {
          if (state !== 'opening') return;
          state = 'waiting';
          try { transmit({type: 'pair', code: String(code)}); } catch (e) { finish(e); }
        });
      } catch (e) { finish(e); }
    });
  }
  return {activate() {}, link: () => request(true), snapshot: () => request(false),
    about: () => tell('先在 AI 客户端安装 EasyEDA_SuperBuddy Skill。打开新工程的图页，使用 SuperBuddy 菜单交给本机 Agent。不开启外部交互也可另存摘要。')};
})();
