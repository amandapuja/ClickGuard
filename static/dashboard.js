(function () {
  const app = document.getElementById('dash-app');
  if (!app) return;

  const csrf = app.dataset.csrf;
  const filterSource = app.dataset.source || 'ALL';
  const filterGroup = app.dataset.group || 'ALL';

  function fmtRel(iso) {
    if (!iso) return '—';
    const d = Date.parse(iso);
    if (Number.isNaN(d)) return '—';
    const sec = Math.max(0, Math.floor((Date.now() - d) / 1000));
    if (sec < 10) return 'Baru saja';
    if (sec < 60) return sec + ' dtk lalu';
    const min = Math.floor(sec / 60);
    if (min < 60) return min + ' mnt lalu';
    const hr = Math.floor(min / 60);
    if (hr < 24) return hr + ' jam lalu';
    return Math.floor(hr / 24) + ' hr lalu';
  }

  function fmtWIB(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    return d.toLocaleTimeString('id-ID', {
      timeZone: 'Asia/Jakarta',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }) + ' WIB';
  }

  function tickClocks() {
    const clockEl = document.getElementById('wib-clock');
    if (clockEl) {
      clockEl.textContent = new Date().toLocaleTimeString('id-ID', {
        timeZone: 'Asia/Jakarta',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
      }) + ' WIB';
    }
    document.querySelectorAll('.rel-time[data-ts]').forEach((el) => {
      el.textContent = fmtRel(el.dataset.ts);
    });
    document.querySelectorAll('.abs-time[data-ts]').forEach((el) => {
      el.textContent = fmtWIB(el.dataset.ts);
    });
  }

  tickClocks();
  setInterval(tickClocks, 1000);

  const statsEl = document.getElementById('stats');
  if (!statsEl) return;

  let s = JSON.parse(statsEl.textContent);
  const initRespEl = document.getElementById('init-respondents');
  let knownIds = new Set(
    initRespEl ? JSON.parse(initRespEl.textContent).map((r) => r.respondent_id + ':' + r.n_cases) : []
  );

  const cs = getComputedStyle(document.documentElement);
  const V = (n) => cs.getPropertyValue(n).trim();
  Chart.defaults.font.family = 'Inter, system-ui, sans-serif';
  Chart.defaults.color = V('--ink2');
  Chart.defaults.borderColor = V('--line');
  const red = V('--red');
  const gray = V('--mute');
  const blue = '#257de0';

  const opt = (extra) =>
    Object.assign(
      {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { x: { grid: { display: false } }, y: { beginAtZero: true, grid: { color: V('--line') } } },
      },
      extra || {}
    );

  const c1 = new Chart('c1', {
    type: 'bar',
    data: {
      labels: s.by_case.map((c) => c.case_id + ' ' + c.pattern),
      datasets: [
        {
          data: s.by_case.map((c) => +(c.p_wrong * 100).toFixed(1)),
          backgroundColor: s.by_case.map((c) => (c.true_label === 'Phishing' ? red : gray)),
          borderRadius: 4,
          maxBarThickness: 44,
        },
      ],
    },
    options: opt({
      scales: {
        x: {
          grid: { display: false },
          ticks: {
            callback: function (v) {
              return this.getLabelForValue(v).split(' ')[0];
            },
          },
        },
        y: { beginAtZero: true, max: 100, title: { display: true, text: '%' }, grid: { color: V('--line') } },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (c) => {
              const k = s.by_case[c.dataIndex];
              return c.parsed.y + '% (' + k.wrong + '/' + k.n + ') · kunci ' + k.true_label;
            },
          },
        },
      },
    }),
  });

  let c2 = null;
  let c3 = null;
  if (s.X) {
    const L = [0, 1, 2, 3, 4, 5];
    c2 = new Chart('c2', {
      type: 'bar',
      data: {
        labels: L,
        datasets: [
          { label: 'Empiris', data: s.X.pmf, backgroundColor: red, borderRadius: 3 },
          { label: 'Binomial(5, p)', data: s.X.binom_pmf, backgroundColor: blue, borderRadius: 3 },
        ],
      },
      options: opt({
        plugins: { legend: { display: true, position: 'bottom' } },
        scales: {
          x: { title: { display: true, text: 'x = jumlah kesalahan' }, grid: { display: false } },
          y: { beginAtZero: true, grid: { color: V('--line') } },
        },
      }),
    });
    c3 = new Chart('c3', {
      type: 'line',
      data: {
        labels: L,
        datasets: [
          {
            data: s.X.cdf,
            stepped: 'before',
            borderColor: V('--ink2'),
            pointBackgroundColor: V('--ink2'),
            borderWidth: 2,
            pointRadius: 4,
          },
        ],
      },
      options: opt({
        scales: {
          x: { title: { display: true, text: 'x' }, grid: { display: false } },
          y: { min: 0, max: 1, title: { display: true, text: 'F(x)' }, grid: { color: V('--line') } },
        },
      }),
    });
  }

  const c4 = new Chart('c4', {
    type: 'bar',
    data: {
      labels: s.time_hist.labels,
      datasets: [{ data: s.time_hist.counts, backgroundColor: gray, borderRadius: 3, categoryPercentage: 1, barPercentage: 0.92 }],
    },
    options: opt({
      scales: {
        x: { grid: { display: false }, title: { display: true, text: 'detik' } },
        y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: V('--line') } },
      },
    }),
  });

  function showToast(msg) {
    const t = document.getElementById('live-toast');
    if (!t) return;
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(window._toastTimer);
    window._toastTimer = setTimeout(() => t.classList.remove('show'), 4200);
  }

  function makeCell(text, cls) {
    const td = document.createElement('td');
    if (cls) td.className = cls;
    td.textContent = text;
    return td;
  }

  function renderRespondents(list, newlyArrivedKeys) {
    const tbody = document.getElementById('live-respondents-body');
    if (!tbody) return;
    tbody.innerHTML = '';
    if (!list.length) {
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      td.colSpan = 7;
      td.textContent = 'Belum ada peserta.';
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    list.forEach((p) => {
      const tr = document.createElement('tr');
      const key = p.respondent_id + ':' + p.n_cases;
      if (newlyArrivedKeys.has(key)) tr.classList.add('row-flash');

      const td1 = document.createElement('td');
      const b = document.createElement('b');
      b.textContent = p.full_name;
      const sub = document.createElement('div');
      sub.className = 'sub-text mono';
      sub.textContent = p.respondent_id + ' · ' + (p.age_group || '—');
      td1.append(b, sub);

      const td2 = document.createElement('td');
      const gBadge = document.createElement('span');
      gBadge.className = 'badge grp';
      gBadge.textContent = p.participant_group;
      const aff = document.createElement('span');
      aff.style.marginLeft = '6px';
      aff.textContent = p.affiliation || '—';
      td2.append(gBadge, aff);

      const td3 = document.createElement('td');
      const st = document.createElement('span');
      st.className = 'badge ' + (p.status === 'Selesai' ? 'done' : 'prog');
      st.textContent = p.status;
      td3.appendChild(st);

      const td4 = document.createElement('td');
      td4.className = 'n';
      if (p.n_cases > 0) {
        const sb = document.createElement('b');
        sb.textContent = p.score + '/' + p.n_cases;
        td4.appendChild(sb);
      } else {
        td4.textContent = '—';
      }

      const td5 = makeCell(p.n_cases > 0 ? p.avg_time.toFixed(1) + ' dtk' : '—', 'n');

      const td6 = document.createElement('td');
      const rel = document.createElement('span');
      rel.className = 'rel-time';
      rel.dataset.ts = p.created_at;
      rel.textContent = fmtRel(p.created_at);
      const abs = document.createElement('div');
      abs.className = 'sub-text abs-time';
      abs.dataset.ts = p.created_at;
      abs.textContent = fmtWIB(p.created_at);
      td6.append(rel, abs);

      const td7 = document.createElement('td');
      const src = document.createElement('span');
      src.className = 'badge ' + (p.source === 'FIELD_OBSERVATION' ? 'real' : 'demo');
      src.textContent = p.source === 'FIELD_OBSERVATION' ? 'Nyata' : 'Simulasi';
      td7.appendChild(src);

      tr.append(td1, td2, td3, td4, td5, td6, td7);
      tbody.appendChild(tr);
    });
  }

  function updateDashboard(payload) {
    const newS = payload.stats;
    if (!newS || !newS.n_responses) return;
    s = newS;

    const set = (id, val) => {
      const e = document.getElementById(id);
      if (e) e.textContent = val;
    };
    set('k-resp', s.n_responses);
    set('k-part', s.n_respondents);
    set('k-acc', (s.accuracy * 100).toFixed(0) + '%');
    set('k-pwrong', s.p_wrong.toFixed(3));
    set('k-miss', s.miss_phishing.k + '/' + s.miss_phishing.n);
    set('k-false', s.false_alarm.k + '/' + s.false_alarm.n);
    if (s.X) {
      set('k-ex', s.X.mean.toFixed(2));
      set('k-varx', s.X.var.toFixed(3));
      set('k-sdx', s.X.sd.toFixed(2));
    }
    set('k-tmean', s.time.mean.toFixed(2));
    set('k-tsd', s.time.sd.toFixed(2));

    if (payload.counts) {
      set('cnt-real', payload.counts.FIELD_OBSERVATION);
      set('cnt-demo', payload.counts.SYNTHETIC_DEMO);
      set('note-real-count', payload.counts.FIELD_OBSERVATION);
      set('note-demo-count', payload.counts.SYNTHETIC_DEMO);
    }

    c1.data.labels = s.by_case.map((c) => c.case_id + ' ' + c.pattern);
    c1.data.datasets[0].data = s.by_case.map((c) => +(c.p_wrong * 100).toFixed(1));
    c1.data.datasets[0].backgroundColor = s.by_case.map((c) => (c.true_label === 'Phishing' ? red : gray));
    c1.update('none');

    if (s.X && c2 && c3) {
      c2.data.datasets[0].data = s.X.pmf;
      c2.data.datasets[1].data = s.X.binom_pmf;
      c2.update('none');
      c3.data.datasets[0].data = s.X.cdf;
      c3.update('none');
    }

    c4.data.labels = s.time_hist.labels;
    c4.data.datasets[0].data = s.time_hist.counts;
    c4.update('none');

    const tc = document.querySelector('#tbl-case tbody');
    if (tc) {
      tc.innerHTML = '';
      s.by_case.forEach((c) => {
        const tr = document.createElement('tr');
        tr.append(
          makeCell(c.case_id),
          makeCell(c.pattern),
          makeCell(c.true_label),
          makeCell(String(c.n), 'n'),
          makeCell(String(c.wrong), 'n'),
          makeCell((c.p_wrong * 100).toFixed(1) + '%', 'n')
        );
        tc.appendChild(tr);
      });
    }

    if (s.X) {
      set('pmf-n', s.n_complete);
      const tp = document.querySelector('#tbl-pmf tbody');
      if (tp) {
        tp.innerHTML = '';
        const rowsSpec = [
          ['Frekuensi', s.X.freq.map((v) => String(v))],
          ['PMF', s.X.pmf.map((v) => v.toFixed(2))],
          ['CDF', s.X.cdf.map((v) => v.toFixed(2))],
          ['Binomial', s.X.binom_pmf.map((v) => v.toFixed(3))],
        ];
        rowsSpec.forEach(([lbl, vals]) => {
          const tr = document.createElement('tr');
          tr.appendChild(makeCell(lbl));
          vals.forEach((v) => tr.appendChild(makeCell(v, 'n')));
          tp.appendChild(tr);
        });
      }
      set(
        'pmf-hint',
        'Binomial(5, p=' +
          s.X.binom_p.toFixed(3) +
          '): E = ' +
          s.X.binom_mean.toFixed(3) +
          ', Var = ' +
          s.X.binom_var.toFixed(3) +
          '. Hanya baseline; asumsi independensi belum tentu terpenuhi.'
      );
    }

    const tg = document.querySelector('#tbl-group tbody');
    if (tg) {
      tg.innerHTML = '';
      s.by_participant_group.forEach((g) => {
        const tr = document.createElement('tr');
        tr.append(
          makeCell(g.name),
          makeCell(String(g.respondents), 'n'),
          makeCell(String(g.n), 'n'),
          makeCell((g.p_wrong * 100).toFixed(1) + '%', 'n')
        );
        tg.appendChild(tr);
      });
    }

    const respList = payload.respondents || [];
    const currentKeys = new Set(respList.map((r) => r.respondent_id + ':' + r.n_cases));
    const newlyArrived = new Set();
    currentKeys.forEach((k) => {
      if (!knownIds.has(k)) newlyArrived.add(k);
    });
    if (newlyArrived.size > 0 && respList.length > 0) {
      const top = respList.find((r) => newlyArrived.has(r.respondent_id + ':' + r.n_cases)) || respList[0];
      const tag = top.status === 'Selesai' ? 'Skor ' + top.score + '/' + top.n_cases : 'Sedang mengisi';
      showToast('Masuk real-time: ' + top.full_name + ' (' + top.participant_group + ') · ' + tag);
    }
    knownIds = currentKeys;
    renderRespondents(respList, newlyArrived);
    set('last-sync', fmtWIB(payload.server_time) || 'Baru saja');
  }

  let liveOn = true;
  let autoSimTimer = null;

  async function pollLive() {
    if (!liveOn) return;
    try {
      const url =
        '/admin/api/live?source=' +
        encodeURIComponent(filterSource) +
        '&group=' +
        encodeURIComponent(filterGroup) +
        '&limit=12';
      const r = await fetch(url, { headers: { Accept: 'application/json' } });
      if (r.ok) {
        const payload = await r.json();
        updateDashboard(payload);
      }
    } catch (_) {
      /* ignore transient network blips */
    }
  }

  setInterval(pollLive, 3000);

  const btnLive = document.getElementById('btn-live-toggle');
  const pill = document.getElementById('live-pill');
  const liveStatus = document.getElementById('live-status');
  if (btnLive && pill && liveStatus) {
    btnLive.addEventListener('click', () => {
      liveOn = !liveOn;
      pill.classList.toggle('paused', !liveOn);
      liveStatus.textContent = liveOn ? 'LIVE · REAL-TIME' : 'DIJEDA';
      btnLive.textContent = liveOn ? 'Jeda Live' : 'Lanjutkan Live';
      if (liveOn) pollLive();
    });
  }

  async function simulateOne() {
    try {
      const r = await fetch('/admin/api/simulate', {
        method: 'POST',
        headers: { 'X-CSRF-Token': csrf, Accept: 'application/json' },
      });
      if (r.ok) {
        await pollLive();
      }
    } catch (_) {}
  }

  const btnSim = document.getElementById('btn-sim-one');
  if (btnSim) {
    btnSim.addEventListener('click', async () => {
      btnSim.disabled = true;
      await simulateOne();
      btnSim.disabled = false;
    });
  }

  const btnAuto = document.getElementById('btn-sim-auto');
  if (btnAuto) {
    btnAuto.addEventListener('click', () => {
      if (autoSimTimer) {
        clearInterval(autoSimTimer);
        autoSimTimer = null;
        btnAuto.textContent = 'Auto-Simulasi: OFF';
        btnAuto.classList.remove('on');
      } else {
        btnAuto.textContent = 'Auto-Simulasi: ON';
        btnAuto.classList.add('on');
        simulateOne();
        autoSimTimer = setInterval(simulateOne, 7000);
      }
    });
  }

  const btnReset = document.getElementById('btn-reset-dummy');
  if (btnReset) {
    btnReset.addEventListener('click', async () => {
      btnReset.disabled = true;
      try {
        const r = await fetch('/admin/api/reset-dummy', {
          method: 'POST',
          headers: { 'X-CSRF-Token': csrf, Accept: 'application/json' },
        });
        if (r.ok) {
          knownIds.clear();
          await pollLive();
          showToast('Data dummy direset ke 100 peserta awal dengan waktu terbaru.');
        }
      } finally {
        btnReset.disabled = false;
      }
    });
  }
})();
