(function () {
  const grp = document.getElementById('group');
  const lbl = document.getElementById('aff-label');
  const inp = document.getElementById('affiliation');
  if (!grp || !lbl || !inp) return;

  const map = {
    Mahasiswa: {
      label: 'Jurusan & Kampus',
      placeholder: 'cth: S1 Teknik Informatika · Telkom University',
      required: true,
    },
    Karyawan: {
      label: 'Divisi & Nama Perusahaan (PT)',
      placeholder: 'cth: IT Support · PT Telkom Indonesia Tbk',
      required: true,
    },
    Siswa: {
      label: 'Kelas & Nama Sekolah',
      placeholder: 'cth: XII MIPA 2 · SMAN 3 Bandung',
      required: true,
    },
    Umum: {
      label: 'Pekerjaan / Domisili (opsional)',
      placeholder: 'cth: Wiraswasta · Bandung',
      required: false,
    },
  };

  function sync() {
    const cfg = map[grp.value] || map.Mahasiswa;
    lbl.textContent = cfg.label;
    inp.placeholder = cfg.placeholder;
    inp.required = cfg.required;
  }

  grp.addEventListener('change', sync);
  sync();
})();
