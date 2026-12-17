(function () {
  const app = document.getElementById('peserta-app');
  if (!app) return;

  const filterSource = app.dataset.source || 'ALL';
  const filterGroup = app.dataset.group || 'ALL';
  const searchInput = document.getElementById('search-q');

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

  function tick() {
    const clk = document.getElementById('wib-clock');
    if (clk) {
      clk.textContent = new Date().toLocaleTimeString('id-ID', {
        timeZone: 'Asia/Jakarta',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
      }) + ' WIB';
    }
    document.querySelectorAll('.rel-time[data-ts]').forEach((el) => (el.textContent = fmtRel(el.dataset.ts)));
    document.querySelectorAll('.abs-time[data-ts]').forEach((el) => (el.textContent = fmtWIB(el.dataset.ts)));
  }

  tick();
  setInterval(tick, 1000);

  function cell(text, cls) {
    const td = document.createElement('td');
    if (cls) td.className = cls;
    td.textContent = text;
    return td;
  }

  function render(list, serverTime) {
    const tbody = document.getElementById('peserta-body');
    const totalEl = document.getElementById('peserta-total');
    const syncEl = document.getElementById('peserta-sync');
    if (totalEl) totalEl.textContent = String(list.length);
    if (syncEl) syncEl.textContent = fmtWIB(serverTime) || 'Baru saja';
    if (!tbody) return;

    tbody.innerHTML = '';
    if (!list.length) {
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      td.colSpan = 11;
      td.textContent = 'Belum ada peserta yang cocok dengan filter.';
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    list.forEach((p) => {
      const tr = document.createElement('tr');
      tr.appendChild(cell(p.respondent_id, 'mono'));

      const tdName = document.createElement('td');
      const b = document.createElement('b');
      b.textContent = p.full_name;
      tdName.appendChild(b);
      tr.appendChild(tdName);

      const tdGrp = document.createElement('td');
      const gb = document.createElement('span');
      gb.className = 'badge grp';
      gb.textContent = p.participant_group;
      tdGrp.appendChild(gb);
      tr.appendChild(tdGrp);

      tr.appendChild(cell(p.affiliation || '—'));
      tr.appendChild(cell(p.age_group || '—'));

      const tdSt = document.createElement('td');
      const sb = document.createElement('span');
      sb.className = 'badge ' + (p.status === 'Selesai' ? 'done' : 'prog');
      sb.textContent = p.status;
      tdSt.appendChild(sb);
      tr.appendChild(tdSt);

      const tdScore = document.createElement('td');
      tdScore.className = 'n';
      if (p.n_cases > 0) {
        const sc = document.createElement('b');
        sc.textContent = p.score + '/' + p.n_cases;
        tdScore.appendChild(sc);
      } else {
        tdScore.textContent = '—';
      }
      tr.appendChild(tdScore);

      tr.appendChild(cell(p.n_cases > 0 ? p.avg_time.toFixed(1) + ' dtk' : '—', 'n'));
      tr.appendChild(cell(p.n_cases > 0 ? p.avg_conf.toFixed(1) + '/5' : '—', 'n'));

      const tdTime = document.createElement('td');
      const rel = document.createElement('span');
      rel.className = 'rel-time';
      rel.dataset.ts = p.created_at;
      rel.textContent = fmtRel(p.created_at);
      const abs = document.createElement('div');
      abs.className = 'sub-text abs-time';
      abs.dataset.ts = p.created_at;
      abs.textContent = fmtWIB(p.created_at);
      tdTime.append(rel, abs);
      tr.appendChild(tdTime);

      const tdSrc = document.createElement('td');
      const sr = document.createElement('span');
      sr.className = 'badge ' + (p.source === 'FIELD_OBSERVATION' ? 'real' : 'demo');
      sr.textContent = p.source === 'FIELD_OBSERVATION' ? 'Nyata' : 'Simulasi';
      tdSrc.appendChild(sr);
      tr.appendChild(tdSrc);

      tbody.appendChild(tr);
    });
  }

  async function refresh() {
    const q = searchInput ? searchInput.value : '';
    const url =
      '/admin/api/live?source=' +
      encodeURIComponent(filterSource) +
      '&group=' +
      encodeURIComponent(filterGroup) +
      '&q=' +
      encodeURIComponent(q);
    try {
      const r = await fetch(url, { headers: { Accept: 'application/json' } });
      if (r.ok) {
        const data = await r.json();
        render(data.respondents || [], data.server_time);
      }
    } catch (_) {}
  }

  setInterval(refresh, 3000);
  if (searchInput) {
    let t = null;
    searchInput.addEventListener('input', () => {
      clearTimeout(t);
      t = setTimeout(refresh, 250);
    });
  }
})();
