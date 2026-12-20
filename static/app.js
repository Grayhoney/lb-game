const urlParams = new URLSearchParams(location.search);
let playerId = urlParams.get('uid') || localStorage.getItem('lb_player_id');
if (!playerId) {
  playerId = 'u_' + Math.random().toString(36).slice(2) + Date.now();
  localStorage.setItem('lb_player_id', playerId);
}

const el = id => document.getElementById(id);
let myRole = 'none';
let pollTimer = null;
let lastLogKey = '';
let lastSelectedChar = '';

const CHAR_META = {
  "来谷唯湖": {atk:15,def:6,spd:9,eva:2,crit:4,q:"lai_q.jpg",full:"lai_full.jpg"},
  "枣铃": {atk:13,def:7,spd:10,eva:4,crit:2,q:"rin_q.jpg",full:"rin_full.jpg"},
  "能美·库特莉亚芙卡": {atk:8,def:5,spd:9,eva:3,crit:2,q:"kud_q.jpg",full:"kud_full.jpg"},
  "神北小毬": {atk:8,def:7,spd:6,eva:3,crit:2,q:"komari_q.jpg",full:"komari_full.jpg"},
  "三枝叶留佳": {atk:10,def:6,spd:8,eva:3,crit:2,q:"futaki_q.jpg",full:"futaki_full.jpg"},
  "西园美鱼": {atk:9,def:4,spd:7,eva:3,crit:3,q:"mio_q.jpg",full:"mio_full.jpg"},
  "笹濑川佐佐美": {atk:14,def:8,spd:7,eva:2,crit:3,q:"sasami_q.jpg",full:"sasami_full.jpg"},
  "二木佳奈多": {atk:9,def:10,spd:6,eva:1,crit:2,q:"kanata_q.jpg",full:"kanata_full.jpg"},
  "朱鹭户沙耶": {atk:15,def:5,spd:9,eva:3,crit:4,q:"saya_q.jpg",full:"saya_full.jpg"},
  "直枝理树": {atk:9,def:7,spd:7,eva:2,crit:2,q:"riki_q.jpg",full:"riki_full.jpg"},
  "枣恭介": {atk:12,def:9,spd:8,eva:2,crit:3,q:"kyousuke_q.jpg",full:"kyousuke_full.jpg"},
  "井之原真人": {atk:13,def:12,spd:6,eva:0,crit:1,q:"masato_q.jpg",full:"masato_full.jpg"},
  "宫泽谦吾": {atk:14,def:10,spd:7,eva:1,crit:2,q:"kengo_q.jpg",full:"kengo_full.jpg"}
};

const ITEMS_LIST = [
  ["Pocky 饼干",14,"佐佐美吃剩的可颂",7,1,2],
  ["饭团",16,"宿舍枕头",6,0,1],
  ["甜甜圈",13,"棒球手套",6,1,2],
  ["棒棒糖",12,"橡皮",7,1,3],
  ["鼓（叶留佳的铃鼓）",18,"直尺",4,0,2],
  ["剑道护手",20,"铅笔",3,0,4],
  ["旧硬币",15,"折纸",9,2,2],
  ["海带小零食",11,"便签纸",7,1,1],
  ["佐佐美吃剩的可颂",17,"黑板擦",6,1,2],
  ["情书",9,"鼓（叶留佳的铃鼓）",10,2,3],
  ["直尺",16,"剑道竹刀",5,0,2],
  ["橡皮",13,"美鱼的漫画书",8,2,2],
  ["粉笔",15,"书签",7,1,2],
  ["铅笔",14,"甜甜圈",8,1,3],
  ["玻璃弹珠",17,"Pocky 饼干",9,3,2],
  ["折纸",12,"棒棒糖",8,2,1],
  ["便签纸",10,"猫铃铛",10,3,1],
  ["书签",11,"旧硬币",9,2,1],
  ["刺绣徽章",18,"食堂咖喱饭",7,1,3],
  ["模拟木刀",21,"刺绣徽章",2,0,4],
  ["棒球",19,"剑道护手",6,1,3],
  ["棒球手套",18,"棒球",4,0,2],
  ["食堂咖喱饭",17,"饭团",5,0,1],
  ["美鱼的漫画书",13,"情书",5,1,2],
  ["剑道竹刀",20,"模拟木刀",3,0,4],
  ["宿舍枕头",14,"来谷的小提琴",4,1,1],
  ["来谷的小提琴",18,"猫粮",2,0,4],
  ["黑板擦",15,"粉笔",5,1,2],
  ["猫粮",12,"海带小零食",7,1,1],
  ["猫铃铛",13,"玻璃弹珠",10,3,2]
];

// ===== BGM =====
const bgm = new Audio('/static/bgm_battle.mp3');
bgm.loop = true;
bgm.volume = 0.7;
let bgmPlaying = false;

function tryPlayBgm() {
  if (bgmPlaying) return;
  bgm.play().then(() => { bgmPlaying = true; }).catch(() => {});
}
function stopBgm() {
  if (bgm.paused && !bgmPlaying) return;
  bgm.pause();
  bgm.currentTime = 0;
  bgmPlaying = false;
}
function unlockAudio() {
  if (bgm.paused) {
    const oldMuted = bgm.muted;
    bgm.muted = true;
    bgm.play().then(() => {
      bgm.pause();
      bgm.currentTime = 0;
      bgm.muted = oldMuted;
    }).catch(() => { bgm.muted = oldMuted; });
  }
}

function show(id) {
  document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
  el(id).classList.add('active');
}
function getNick() { return (el('nickname').value || '').trim(); }

async function api(url, method='GET', body=null) {
  const opt = { method, headers: {'Content-Type':'application/json'}, cache: 'no-store' };
  if (body) opt.body = JSON.stringify(body);
  const r = await fetch(url, opt);
  const text = await r.text();
  let data = {};
  try { data = JSON.parse(text); } catch (e) { data = { raw: text }; }
  if (!r.ok) {
    data._http_status = r.status;
  }
  return data;
}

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
  if (!data.ranking || !data.ranking.length) {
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
  unlockAudio();
  const name = getNick();
  if (!name) { alert('战斗请先输入昵称'); return; }
  const res = await api('/api/join_battle', 'POST', {player_id: playerId, name});
  if (!res.ok) { alert(res.msg || JSON.stringify(res)); return; }
  myRole = 'fighter';
  show('screen-room');
  startPoll();
};

el('btn-watch').onclick = async () => {
  unlockAudio();
  await api('/api/watch', 'POST', {player_id: playerId, name: getNick() || '观众'});
  myRole = 'spectator';
  show('screen-room');
  startPoll();
};

el('btn-leave-room').onclick = async () => {
  stopPoll();
  stopBgm();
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

  const charPanel = el('char-select-panel');
  const amFighter = s.fighters.some(f => f.id === playerId);
  const myFighter = s.fighters.find(f => f.id === playerId);
  if (amFighter && (s.phase === 'choosing' || s.phase === 'idle')) {
    charPanel.classList.remove('hidden');
    renderCharGrid(myFighter);
  } else {
    charPanel.classList.add('hidden');
  }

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

  const battlePanel = el('battle-panel');
  if (s.battle && (s.phase === 'fighting' || s.phase === 'finished')) {
    battlePanel.classList.remove('hidden');
    fillBattlePlayer('bp0', s.battle.players[0]);
    fillBattlePlayer('bp1', s.battle.players[1]);
  } else {
    battlePanel.classList.add('hidden');
  }

  if (s.phase === 'fighting') {
    tryPlayBgm();
  } else {
    stopBgm();
  }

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
  if (grid.dataset.built !== '1') {
    grid.innerHTML = '';
    Object.entries(CHAR_META).forEach(([charName, m]) => {
      const card = document.createElement('div');
      card.className = 'char-card';
      card.dataset.char = charName;
      card.innerHTML =
        '<img src="/static/' + m.q + '" alt="' + charName + '" draggable="false">' +
        '<div class="cname">' + charName + '</div>' +
        '<div>攻' + m.atk + ' 防' + m.def + ' 机' + m.spd + '</div>' +
        '<div>闪' + m.eva + '% 暴' + m.crit + '%</div>';

      card.addEventListener('click', async () => {
        lastSelectedChar = charName;
        grid.querySelectorAll('.char-card').forEach(c => {
          c.classList.toggle('selected', c.dataset.char === charName);
        });
        try {
          const res = await api('/api/choose_char', 'POST', {
            player_id: playerId,
            char: charName
          });
          if (!res.ok) {
            alert('选择失败：' + JSON.stringify(res));
          }
          poll();
        } catch (e) {
          alert('请求出错：' + e.message);
        }
      });
      grid.appendChild(card);
    });
    grid.dataset.built = '1';
  }

  const selected = myFighter.char || lastSelectedChar;
  grid.querySelectorAll('.char-card').forEach(c => {
    c.classList.toggle('selected', c.dataset.char === selected);
  });

  const btn = el('btn-ready');
  btn.textContent = myFighter.ready ? '已准备（点击取消）' : '准备';
  btn.onclick = async () => {
    unlockAudio();
    if (!myFighter.char && !lastSelectedChar) { alert('请先选择角色'); return; }
    const res = await api('/api/ready', 'POST', {player_id: playerId, ready: !myFighter.ready});
    if (!res.ok) alert('准备失败：' + JSON.stringify(res));
    poll();
  };
}

function renderVoteGrid(s) {
  const grid = el('vote-grid');
  if (!grid.dataset.built) {
    grid.innerHTML = '';
    ITEMS_LIST.forEach(([name, atk, counter, spd, eva, crit]) => {
      const d = document.createElement('div');
      d.className = 'item-card';
      d.dataset.item = name;
      d.innerHTML = `<div class="iname">${name}</div>
        <div>攻${atk} 克【${counter}】</div>
        <div>机${spd} 闪${eva}% 暴${crit}%</div>
        <div class="ivote"></div>`;
      d.onclick = async () => {
        unlockAudio();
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
  const meta = CHAR_META[p.char] || {};
  box.querySelector('.bp-name').textContent = p.name;
  box.querySelector('.bp-char').textContent = p.char;
  box.querySelector('.hp-text').textContent = `${p.hp}/100`;
  box.querySelector('.hp-fill').style.width = (p.hp / 100 * 100) + '%';
  box.querySelector('.bp-item').textContent = `武器：${p.item}`;
  const img = box.querySelector('.bp-img');
  const src = meta.full ? `/static/${meta.full}` : '';
  if (img.getAttribute('src') !== src) img.setAttribute('src', src);
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, function(c) {
    return {
      '&': '&' + 'amp;',
      '<': '&' + 'lt;',
      '>': '&' + 'gt;',
      '"': '&' + 'quot;',
      "'": '&' + '#39;'
    }[c];
  });
}
