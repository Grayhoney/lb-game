const urlParams = new URLSearchParams(location.search);
let playerId = urlParams.get('uid') || localStorage.getItem('lb_player_id');
if (!playerId) {
  playerId = 'u_' + Math.random().toString(36).slice(2) + Date.now();
  localStorage.setItem('lb_player_id', playerId);
}

const el = id => document.getElementById(id);
let myRole = 'none';      // fighter / spectator
let pollTimer = null;
let lastLogKey = '';
let selectedChar = null;

function show(id) {
  document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
  el(id).classList.add('active');
}

function getNick() {
  return (el('nickname').value || '').trim();
}

async function api(url, method='GET', body=null) {
  const opt = { method, headers: {'Content-Type':'application/json'} };
  if (body) opt.body = JSON.stringify(body);
  const r = await fetch(url, opt);
  return r.json();
}

// 初始化
el('nickname').value = urlParams.get('nick') || localStorage.getItem('lb_nickname') || '';
el('nickname').oninput = () => {
  if (!urlParams.get('uid')) localStorage.setItem('lb_nickname', el('nickname').value);
};

el('btn-go-battle').onclick = () => show('screen-mode');
el('btn-go-rank').onclick = async () => {
  show('screen-rank');
  const data = await api('/api/ranking');
  const box = el('rank-list');
  box.innerHTML = '';
  if (!data.ranking.length) {
    box.innerHTML = '<div style="text-align:center;color:#aaa">暂无战绩</div>';
    return;
  }
  data.ranking.forEach((r, i) => {
    const d = document.createElement('div');
    d.className = 'rank-row';
    d.innerHTML = `<span class="idx">${i+1}</span>
      <span class="rname">${esc(r.name)}</span>
      <span class="rwins">${r.wins} 胜</span>`;
    box.appendChild(d);
  });
};
el('btn-back-home').onclick = () => show('screen-home');
el('btn-back-home2').onclick = () => show('screen-home');

el('btn-fight').onclick = async () => {
  const name = getNick();
  if (!name) { alert('战斗请先输入昵称'); return; }
  const res = await api('/api/join_battle', 'POST', {player_id: playerId, name});
  if (!res.ok) { alert(res.msg || '无法加入'); return; }
  myRole = 'fighter';
  selectedChar = null;
  show('screen-room');
  startPoll();
};

el('btn-watch').onclick = async () => {
  await api('/api/watch', 'POST', {player_id: playerId, name: getNick() || '观众'});
  myRole = 'spectator';
  show('screen-room');
  startPoll();
};

el('btn-leave-room').onclick = async () => {
  stopPoll();
  if (myRole === 'fighter') {
    await api('/api/leave_battle', 'POST', {player_id: playerId, name: getNick()});
  }
  myRole = 'none';
  show('screen-home');
};

function startPoll() {
  stopPoll();
  poll();
  pollTimer = setInterval(poll, 1000);
}
function stopPoll() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
}

async function poll() {
  try {
    const s = await api(`/api/room_state?player_id=${encodeURIComponent(playerId)}`);
    render(s);
  } catch (e) {}
}

function render(s) {
  el('room-role').textContent =
    myRole === 'fighter' ? '战斗席' : (myRole === 'spectator' ? '观战席' : '房间');

  const phases = {
    idle: '等待玩家...',
    choosing: '等待战斗者选择角色并准备...',
    voting: '观众投票选武器中...',
    fighting: '⚔️ 自动对战中...',
    finished: s.winner ? `🏆 ${s.winner.name} 获胜！` : '战斗结束'
  };
  el('status-box').textContent = phases[s.phase] || s.phase;

  // 角色选择
  const charPanel = el('char-select-panel');
  const amFighter = s.fighters.some(f => f.id === playerId);
  const myFighter = s.fighters.find(f => f.id === playerId);
  if (amFighter && (s.phase === 'choosing' || s.phase === 'idle')) {
    charPanel.classList.remove('hidden');
    renderCharGrid(myFighter);
  } else {
    charPanel.classList.add('hidden');
  }

  // 投票
  const votePanel = el('vote-panel');
  if (s.phase === 'voting') {
    votePanel.classList.remove('hidden');
    el('vote-timer').textContent = `剩余 ${s.vote_remaining} 秒`;
    if (amFighter) {
      el('vote-title').textContent = '观众投票选武器中（战斗者不能投票）';
      el('vote-grid').innerHTML = '<div style="color:#aaa;padding:8px">等待观众投票...</div>';
    } else {
      el('vote-title').textContent = '点击你支持的武器投票（可改票）';
      renderVoteGrid(s);
    }
  } else {
    votePanel.classList.add('hidden');
  }

  // 战斗
  const battlePanel = el('battle-panel');
  if (s.battle && (s.phase === 'fighting' || s.phase === 'finished')) {
    battlePanel.classList.remove('hidden');
    const p0 = s.battle.players[0], p1 = s.battle.players[1];
    fillBattlePlayer('bp0', p0);
    fillBattlePlayer('bp1', p1);
  } else {
    battlePanel.classList.add('hidden');
  }

  // 日志
  const logKey = JSON.stringify(s.log);
  if (logKey !== lastLogKey) {
    const box = el('log-box');
    box.innerHTML = s.log.map(l => `<div>${esc(l)}</div>`).join('');
    box.scrollTop = box.scrollHeight;
    lastLogKey = logKey;
  }
}

function renderCharGrid(myFighter) {
  const grid = el('char-grid');
  const chars = {
    "来谷唯湖": [15,6,9], "枣铃": [13,8,10], "能美·库特莉亚芙卡": [8,5,9],
    "神北小毬": [7,7,6], "三枝叶留佳": [10,6,8], "西园美鱼": [9,4,7],
    "笹濑川佐佐美": [14,8,7], "二木佳奈多": [9,10,6], "朱鹭户沙耶": [15,5,9],
    "直枝理树": [8,7,7], "枣恭介": [12,9,8], "井之原真人": [13,12,6],
    "宫泽谦吾": [14,10,7]
  };
  if (grid.dataset.built === '1') {
    // 更新选中样式
    grid.querySelectorAll('.char-card').forEach(c => {
      c.classList.toggle('selected', c.dataset.char === myFighter.char);
    });
  } else {
    grid.innerHTML = '';
    Object.entries(chars).forEach(([name, [atk, def, spd]]) => {
      const d = document.createElement('div');
      d.className = 'char-card';
      d.dataset.char = name;
      d.innerHTML = `<div class="cname">${name}</div>
        <div>攻 ${atk} · 防 ${def} · 机 ${spd}</div>`;
      d.onclick = async () => {
        await api('/api/choose_char', 'POST', {player_id: playerId, char: name});
        poll();
      };
      grid.appendChild(d);
    });
    grid.dataset.built = '1';
  }
  const btn = el('btn-ready');
  btn.textContent = myFighter.ready ? '已准备（点击取消）' : '准备';
  btn.onclick = async () => {
    if (!myFighter.char) { alert('请先选择角色'); return; }
    await api('/api/ready', 'POST', {player_id: playerId, ready: !myFighter.ready});
    poll();
  };
}

const ITEMS_LIST = [
  ["Pocky 饼干",14,"粉笔",7],["饭团",16,"便签纸",6],["甜甜圈",13,"玻璃弹珠",6],
  ["棒棒糖",12,"橡皮",7],["鼓",18,"直尺",4],["剑道护手",20,"铅笔",3],
  ["旧硬币",15,"折纸",9],["海带小零食",11,"书签",7],["可颂",17,"粉笔",6],
  ["情书",9,"鼓",10],["直尺",16,"折纸",5],["橡皮",13,"铅笔",8],
  ["粉笔",15,"书签",7],["铅笔",14,"便签纸",8],["玻璃弹珠",17,"海带小零食",9],
  ["折纸",12,"棒棒糖",8],["便签纸",10,"鼓",10],["书签",11,"旧硬币",9],
  ["刺绣徽章",18,"玻璃弹珠",7],["模拟木刀",21,"刺绣徽章",2],["棒球",19,"剑道护手",6],
  ["棒球手套",18,"棒球",4],["食堂咖喱饭",17,"饭团",5],["美鱼的漫画书",13,"情书",5],
  ["剑道竹刀",20,"模拟木刀",3],["宿舍枕头",14,"便签纸",4],["来谷的小提琴",18,"鼓",2],
  ["黑板擦",15,"粉笔",5],["猫粮",12,"海带小零食",7],["猫铃铛",13,"玻璃弹珠",10]
];

function renderVoteGrid(s) {
  const grid = el('vote-grid');
  if (!grid.dataset.built) {
    grid.innerHTML = '';
    ITEMS_LIST.forEach(([name, atk, counter, spd]) => {
      const d = document.createElement('div');
      d.className = 'item-card';
      d.dataset.item = name;
      d.innerHTML = `<div class="iname">${name}</div>
        <div>攻${atk} 克【${counter}】 机${spd}</div>
        <div class="ivote"></div>`;
      d.onclick = async () => {
        await api('/api/vote', 'POST', {player_id: playerId, item: name});
        poll();
      };
      grid.appendChild(d);
    });
    grid.dataset.built = '1';
  }
  grid.querySelectorAll('.item-card').forEach(c => {
    const name = c.dataset.item;
    const cnt = s.votes[name] || 0;
    c.classList.toggle('mine', s.my_vote === name);
    c.querySelector('.ivote').textContent = cnt ? `${cnt} 票` : '';
  });
}

function fillBattlePlayer(id, p) {
  const box = el(id);
  box.querySelector('.bp-name').textContent = p.name;
  box.querySelector('.bp-char').textContent = p.char;
  box.querySelector('.hp-text').textContent = `${p.hp}/500`;
  box.querySelector('.hp-fill').style.width = (p.hp / 500 * 100) + '%';
  box.querySelector('.bp-item').textContent = `武器：${p.item}`;
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, c => ({
    '&':'&','<':'<','>':'>','"':'"',"'":''}[c]));
}