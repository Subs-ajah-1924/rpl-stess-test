(() => {
  const S = Store;
  const app = document.getElementById('app');
  const HARI = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat'];
  const STATUS = { draf: 'Draf', diajukan: 'Menunggu validasi', disetujui: 'Disetujui', revisi: 'Perlu revisi' };
  const HOME = { mahasiswa: 'beranda', dosen: 'validasi', admin: 'matakuliah' };
  const MENU = {
    mahasiswa: [['beranda', 'Beranda'], ['katalog', 'Mata kuliah'], ['krs', 'Isi KRS'], ['cetak', 'Cetak KRS']],
    dosen: [['validasi', 'Validasi KRS']],
    admin: [['matakuliah', 'Kelola mata kuliah']]
  };
  let me = null, q = '', modal = null, toastTimer;

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const jam = m => String(Math.floor(m / 60)).padStart(2, '0') + '.' + String(m % 60).padStart(2, '0');
  const waktu = c => `${HARI[c.hari]}, ${jam(c.mulai)}–${jam(c.selesai)}`;
  const badge = s => `<span class="badge ${s}">${STATUS[s]}</span>`;
  const go = r => { if (location.hash === '#/' + r) render(); else location.hash = '#/' + r; };
  const head = (title, sub, extra = '') => `<header class="page-head"><div><h1>${title}</h1><p>${sub}</p></div>${extra}</header>`;

  function toast(msg, bad) {
    document.querySelector('.toast')?.remove();
    const t = Object.assign(document.createElement('div'), { className: 'toast' + (bad ? ' bad' : ''), textContent: msg });
    t.setAttribute('role', 'status');
    document.body.appendChild(t);
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.remove(), 3000);
  }

  // Jadwal mingguan: elemen utama di halaman KRS dan validasi
  function timetable(courses) {
    const start = 420, end = 1020, pct = m => ((m - start) / (end - start)) * 100;
    const hours = []; for (let m = 480; m <= 960; m += 120) hours.push(m);
    return `<div class="tt" aria-label="Jadwal mingguan">
      <div class="tt-hours">${hours.map(h => `<span style="top:${pct(h)}%">${jam(h)}</span>`).join('')}</div>
      ${HARI.map((d, i) => `<div class="tt-day"><b>${d}</b><div class="tt-col">
        ${hours.map(h => `<i style="top:${pct(h)}%"></i>`).join('')}
        ${courses.filter(c => c.hari === i).map(c => `<div class="tt-block" style="top:${pct(c.mulai)}%;height:${pct(c.selesai) - pct(c.mulai)}%">
          <strong>${esc(c.nama)}</strong><span>${jam(c.mulai)}, ${esc(c.ruang)}</span></div>`).join('')}
      </div></div>`).join('')}
    </div>`;
  }

  function sksMeter(uid) {
    const t = S.totalSks(uid), m = S.maxSks(S.user(uid));
    return `<div class="meter"><div class="meter-top"><span><b>${t}</b> dari ${m} SKS</span><span>Sisa ${m - t}</span></div>
      <div class="bar"><i style="width:${Math.min(100, (t / m) * 100)}%"></i></div></div>`;
  }

  function trail(status) {
    const step = { draf: 0, revisi: 0, diajukan: 1, disetujui: 3 }[status];
    return `<ol class="trail">${['Isi KRS', 'Validasi dosen wali', 'Cetak KRS'].map((l, i) =>
      `<li class="${i < step || (status === 'disetujui') ? 'done' : i === step ? 'now' : ''}">${l}</li>`).join('')}</ol>`;
  }

  const V = {};

  V.login = () => `<main class="login">
    <section class="login-side">
      <div class="brand"><span class="mark">UN</span>SIAKAD Nusantara</div>
      <div><h1>Isi KRS, validasi, dan cetak dalam satu tempat.</h1>
      <p>Semester ${S.db().semester.nama}. Pengisian ditutup ${S.db().semester.batasKrs}.</p></div>
      <div class="mini-week" aria-hidden="true">${[[18, 30], [44, 26], [8, 34], [52, 28], [24, 22]].map(([t, h]) => `<span><i style="top:${t}%;height:${h}%"></i></span>`).join('')}</div>
    </section>
    <section class="login-form"><form data-form="login">
      <h2>Masuk ke akun</h2>
      <label>NIM atau nama pengguna<input name="username" autocomplete="username" required value="2310512001"></label>
      <label>Kata sandi<input name="password" type="password" autocomplete="current-password" required value="mahasiswa123"></label>
      <p class="error" role="alert"></p>
      <button class="btn primary block">Masuk</button>
      <div class="demo"><p>Akun simulasi</p><div>
        <button type="button" class="btn" data-demo="2310512001|mahasiswa123">Mahasiswa</button>
        <button type="button" class="btn" data-demo="dosen|dosen123">Dosen wali</button>
        <button type="button" class="btn" data-demo="admin|admin123">Admin</button></div></div>
    </form></section></main>`;

  V.beranda = () => {
    const k = S.krs(me.id), w = S.user(me.dosenWali), items = S.list(me.id);
    const cta = { draf: ['krs', 'Lanjutkan isi KRS', 'KRS belum diajukan. Periksa pilihan kelas, lalu ajukan ke dosen wali.'],
      revisi: ['krs', 'Perbaiki KRS', 'Dosen wali meminta perbaikan.'],
      diajukan: ['krs', 'Lihat KRS', 'KRS sudah dikirim dan menunggu keputusan dosen wali.'],
      disetujui: ['cetak', 'Cetak KRS', 'KRS disetujui. Kamu bisa mencetaknya sekarang.'] }[k.status];
    return head(`Halo, ${esc(me.nama.split(' ')[0])}`, `${me.nim}, ${me.prodi}, semester ${me.semester}`) + `
    <section class="panel status-panel">
      <div class="row between"><h2>KRS ${S.db().semester.nama}</h2>${badge(k.status)}</div>
      ${trail(k.status)}
      <p>${cta[2]}</p>
      ${k.status === 'revisi' ? `<blockquote>${esc(k.catatan)}</blockquote>` : ''}
      <button class="btn primary" data-go="${cta[0]}">${cta[1]}</button>
    </section>
    <div class="grid-2">
      <section class="panel"><h2>Akademik</h2>
        <dl class="facts"><div><dt>IPK</dt><dd>${me.ipk.toFixed(2)}</dd></div><div><dt>IPS terakhir</dt><dd>${me.ips.toFixed(2)}</dd></div><div><dt>Batas SKS</dt><dd>${S.maxSks(me)}</dd></div></dl>
        ${sksMeter(me.id)}
        <p class="muted">Dosen wali: ${esc(w.nama)}</p></section>
      <section class="panel"><h2>Kelas yang dipilih</h2>
        ${items.length ? `<ul class="plain">${items.map(c => `<li><div><b>${esc(c.nama)}</b><span>${waktu(c)}</span></div><em>${c.sks} SKS</em></li>`).join('')}</ul>`
          : '<p class="muted">Belum ada kelas. Buka Isi KRS untuk memilih.</p>'}</section>
    </div>`;
  };

  const match = c => (c.nama + ' ' + c.kode + ' ' + c.dosen).toLowerCase().includes(q.toLowerCase());
  const search = () => `<input class="search" data-search placeholder="Cari nama, kode, atau dosen" aria-label="Cari mata kuliah" value="${esc(q)}">`;
  const kuota = c => `<span class="kuota ${c.terisi >= c.kuota ? 'full' : ''}">${c.terisi}/${c.kuota}</span>`;

  V.katalog = () => head('Mata kuliah', `Kelas yang dibuka pada semester ${S.db().semester.nama}`, search()) + `
    <section class="panel flush"><table><thead><tr><th>Kode</th><th>Mata kuliah</th><th>SKS</th><th>Kelas</th><th>Jadwal</th><th>Ruang</th><th>Dosen</th><th>Terisi</th></tr></thead>
    <tbody>${S.db().courses.filter(match).map(c => `<tr><td>${c.kode}</td><td><b>${esc(c.nama)}</b></td><td>${c.sks}</td><td>${c.kelas}</td><td>${waktu(c)}</td><td>${esc(c.ruang)}</td><td>${esc(c.dosen)}</td><td>${kuota(c)}</td></tr>`).join('') || '<tr><td colspan="8">Tidak ada kelas yang cocok. Coba kata kunci lain.</td></tr>'}</tbody></table></section>`;

  V.krs = () => {
    const k = S.krs(me.id), lock = S.locked(me.id);
    const msg = k.status === 'revisi' ? `<div class="note warn"><b>Catatan dosen wali:</b> ${esc(k.catatan)}</div>`
      : k.status === 'diajukan' ? '<div class="note">KRS dikunci selama menunggu validasi.</div>'
      : k.status === 'disetujui' ? '<div class="note ok">KRS sudah disetujui dan tidak bisa diubah.</div>' : '';
    return head('Isi KRS', `Semester ${S.db().semester.nama}, ditutup ${S.db().semester.batasKrs}`, badge(k.status)) + msg + `
    <div class="krs-layout">
      <section class="panel flush pick"><div class="pad">${search()}</div><ul class="offers">${S.db().courses.filter(match).map(c => {
        const taken = k.items.includes(c.id), why = taken ? null : S.blocker(me.id, c.id);
        return `<li class="${taken ? 'taken' : ''}"><div><b>${esc(c.nama)}</b>
          <span>${c.kode} kelas ${c.kelas}, ${c.sks} SKS</span><span>${waktu(c)}, terisi ${kuota(c)}</span>
          ${why && !lock ? `<small>${esc(why)}</small>` : ''}</div>
          ${taken ? (lock ? '<em>Diambil</em>' : `<button class="btn danger" data-remove="${c.id}">Hapus</button>`)
            : `<button class="btn" data-add="${c.id}" ${why ? 'disabled' : ''}>Ambil</button>`}</li>`;
      }).join('')}</ul></section>
      <section class="panel plan">${sksMeter(me.id)}${timetable(S.list(me.id))}
        <div class="row end">${lock ? `<button class="btn primary" data-go="${k.status === 'disetujui' ? 'cetak' : 'beranda'}">${k.status === 'disetujui' ? 'Cetak KRS' : 'Kembali ke beranda'}</button>`
          : `<button class="btn primary" data-submit ${k.items.length ? '' : 'disabled'}>Ajukan ke dosen wali</button>`}</div>
      </section></div>`;
  };

  V.cetak = () => {
    const k = S.krs(me.id), ok = k.status === 'disetujui', w = S.user(me.dosenWali);
    return head('Cetak KRS', ok ? 'Periksa isinya, lalu cetak atau simpan sebagai PDF.' : 'Tombol cetak aktif setelah dosen wali menyetujui KRS.',
      `<button class="btn primary" data-print ${ok ? '' : 'disabled'}>Cetak KRS</button>`) + `
    <article class="sheet">
      <div class="kop"><span class="mark">UN</span><div><b>Universitas Nusantara</b><span>Fakultas Ilmu Komputer</span></div></div>
      <h2>Kartu Rencana Studi</h2><p class="center">Semester ${S.db().semester.nama}</p>
      <dl class="ident"><dt>Nama</dt><dd>${esc(me.nama)}</dd><dt>NIM</dt><dd>${me.nim}</dd><dt>Program studi</dt><dd>${me.prodi}</dd><dt>Dosen wali</dt><dd>${esc(w.nama)}</dd></dl>
      <table><thead><tr><th>No</th><th>Kode</th><th>Mata kuliah</th><th>Kelas</th><th>Jadwal</th><th>SKS</th></tr></thead>
      <tbody>${S.list(me.id).map((c, i) => `<tr><td>${i + 1}</td><td>${c.kode}</td><td>${esc(c.nama)}</td><td>${c.kelas}</td><td>${waktu(c)}</td><td>${c.sks}</td></tr>`).join('')}
      <tr class="total"><td colspan="5">Total SKS</td><td>${S.totalSks(me.id)}</td></tr></tbody></table>
      <div class="sign"><div><span>Mahasiswa</span><b>${esc(me.nama)}</b></div>
        <div><span>Dosen wali</span>${ok ? `<i class="stamp">Disetujui<small>${k.tanggal}</small></i>` : '<i class="stamp wait">Belum disetujui</i>'}<b>${esc(w.nama)}</b></div></div>
      <p class="disclaimer">Dokumen simulasi untuk tugas kuliah, bukan dokumen resmi.</p>
    </article>`;
  };

  V.validasi = () => {
    const mhs = S.db().users.filter(u => u.role === 'mahasiswa' && u.dosenWali === me.id);
    const count = s => mhs.filter(u => S.krs(u.id).status === s).length;
    return head('Validasi KRS', `Mahasiswa perwalian, semester ${S.db().semester.nama}`) + `
    <dl class="summary"><div><dt>Menunggu validasi</dt><dd>${count('diajukan')}</dd></div><div><dt>Disetujui</dt><dd>${count('disetujui')}</dd></div><div><dt>Belum diajukan</dt><dd>${count('draf') + count('revisi')}</dd></div></dl>
    <section class="panel flush"><table><thead><tr><th>Mahasiswa</th><th>NIM</th><th>IPS</th><th>SKS diambil</th><th>Status</th><th></th></tr></thead>
    <tbody>${mhs.map(u => `<tr><td><b>${esc(u.nama)}</b></td><td>${u.nim}</td><td>${u.ips.toFixed(2)}</td><td>${S.totalSks(u.id)} / ${S.maxSks(u)}</td><td>${badge(S.krs(u.id).status)}</td>
      <td class="right"><button class="btn ${S.krs(u.id).status === 'diajukan' ? 'primary' : ''}" data-go="periksa/${u.id}">${S.krs(u.id).status === 'diajukan' ? 'Periksa' : 'Lihat'}</button></td></tr>`).join('')}</tbody></table></section>`;
  };

  V.periksa = uid => {
    const u = S.user(uid);
    if (!u || u.dosenWali !== me.id) return head('Data tidak ditemukan', 'Kembali ke daftar validasi.');
    const k = S.krs(uid);
    return `<button class="back" data-go="validasi">Kembali ke daftar</button>` +
      head(`KRS ${esc(u.nama)}`, `${u.nim}, IPK ${u.ipk.toFixed(2)}, IPS terakhir ${u.ips.toFixed(2)}`, badge(k.status)) + `
    <div class="krs-layout review">
      <section class="panel flush"><ul class="offers">${S.list(uid).map(c => `<li><div><b>${esc(c.nama)}</b><span>${c.kode} kelas ${c.kelas}, ${c.sks} SKS</span><span>${waktu(c)}, terisi ${kuota(c)}</span></div></li>`).join('') || '<li>Belum ada kelas dipilih.</li>'}</ul></section>
      <section class="panel plan">${sksMeter(uid)}${timetable(S.list(uid))}
      ${k.status === 'diajukan' ? `<label>Catatan untuk mahasiswa<textarea id="note" rows="2" placeholder="Wajib diisi jika meminta revisi"></textarea></label>
        <div class="row end"><button class="btn danger" data-reject="${uid}">Minta revisi</button><button class="btn primary" data-approve="${uid}">Setujui KRS</button></div>`
        : `<div class="note">${{ disetujui: 'KRS ini sudah disetujui pada ' + k.tanggal + '.', revisi: 'Menunggu perbaikan dari mahasiswa. Catatan: ' + esc(k.catatan), draf: 'Mahasiswa belum mengajukan KRS.' }[k.status]}</div>`}
      </section></div>`;
  };

  V.matakuliah = () => head('Kelola mata kuliah', `${S.db().courses.length} kelas dibuka pada semester ${S.db().semester.nama}`,
    `<div class="row">${search()}<button class="btn primary" data-edit="">Tambah kelas</button></div>`) + `
    <section class="panel flush"><table><thead><tr><th>Kode</th><th>Mata kuliah</th><th>SKS</th><th>Kelas</th><th>Jadwal</th><th>Ruang</th><th>Terisi</th><th></th></tr></thead>
    <tbody>${S.db().courses.filter(match).map(c => `<tr><td>${c.kode}</td><td><b>${esc(c.nama)}</b><span class="sub">${esc(c.dosen)}</span></td><td>${c.sks}</td><td>${c.kelas}</td><td>${waktu(c)}</td><td>${esc(c.ruang)}</td><td>${kuota(c)}</td>
      <td class="right nowrap"><button class="btn" data-edit="${c.id}">Ubah</button> <button class="btn danger" data-delete="${c.id}">Hapus</button></td></tr>`).join('')}</tbody></table></section>`;

  function courseModal(id) {
    const c = id ? S.course(id) : { kode: '', nama: '', sks: 3, smt: 6, kelas: 'A', hari: 0, mulai: 480, selesai: 630, ruang: '', dosen: '', kuota: 40 };
    const t = m => jam(m).replace('.', ':');
    const f = (label, name, val, type = 'text', extra = '') => `<label>${label}<input name="${name}" type="${type}" value="${esc(val)}" required ${extra}></label>`;
    return `<div class="overlay"><form class="modal" data-form="course" data-id="${id}" role="dialog" aria-modal="true" aria-label="Data kelas">
      <h2>${id ? 'Ubah kelas' : 'Tambah kelas'}</h2>
      <div class="fields">${f('Kode', 'kode', c.kode)}${f('Kelas', 'kelas', c.kelas)}
      <div class="wide">${f('Nama mata kuliah', 'nama', c.nama)}</div>
      <div class="wide">${f('Dosen pengampu', 'dosen', c.dosen)}</div>
      ${f('SKS', 'sks', c.sks, 'number', 'min="1" max="6"')}${f('Kuota', 'kuota', c.kuota, 'number', 'min="1"')}
      <label>Hari<select name="hari">${HARI.map((h, i) => `<option value="${i}" ${i === c.hari ? 'selected' : ''}>${h}</option>`).join('')}</select></label>
      ${f('Ruang', 'ruang', c.ruang)}${f('Jam mulai', 'mulai', t(c.mulai), 'time', 'min="07:00" max="17:00"')}${f('Jam selesai', 'selesai', t(c.selesai), 'time', 'min="07:00" max="17:00"')}</div>
      <p class="error" role="alert"></p>
      <div class="row end"><button type="button" class="btn" data-close>Batal</button><button class="btn primary">Simpan kelas</button></div>
    </form></div>`;
  }

  function render() {
    let [route, arg] = location.hash.replace('#/', '').split('/');
    if (!me) { app.innerHTML = V.login(); return; }
    const allowed = MENU[me.role].map(m => m[0]).concat(me.role === 'dosen' ? ['periksa'] : []);
    if (!allowed.includes(route)) route = HOME[me.role];
    const active = route === 'periksa' ? 'validasi' : route;
    app.innerHTML = `<div class="shell"><aside class="side">
      <div class="brand"><span class="mark">UN</span>SIAKAD Nusantara</div>
      <nav>${MENU[me.role].map(([r, l]) => `<a href="#/${r}" class="${r === active ? 'on' : ''}">${l}</a>`).join('')}</nav>
      <div class="who"><b>${esc(me.nama)}</b><span>${{ mahasiswa: 'Mahasiswa', dosen: 'Dosen wali', admin: 'Admin akademik' }[me.role]}</span>
        <button data-logout>Keluar</button></div></aside>
      <main class="content">${V[route](arg)}</main></div>${modal !== null ? courseModal(modal) : ''}`;
  }

  async function signIn(u, p) {
    let found;
    try { found = await S.login(u, p); }
    catch (e) { const el = document.querySelector('.error'); if (el) el.textContent = e.message; return; }
    if (!found) { const el = document.querySelector('.error'); if (el) el.textContent = 'NIM/nama pengguna atau kata sandi salah.'; return; }
    me = found; q = '';
    go(HOME[me.role]);
  }

  document.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return;
    const d = b.dataset;
    if (d.demo) return signIn(...d.demo.split('|'));
    if (d.go) { q = ''; return go(d.go); }
    if ('logout' in d) { S.logout(); me = null; q = ''; modal = null; return go('login'); }
    if (d.add) { const why = await S.add(me.id, d.add); if (why) toast(why, true); return render(); }
    if (d.remove) { await S.remove(me.id, d.remove); return render(); }
    if ('submit' in d) { const err = await S.submit(me.id); toast(err || 'KRS diajukan ke dosen wali', !!err); return render(); }
    if (d.approve) { const err = await S.approve(d.approve); toast(err || 'KRS disetujui', !!err); return render(); }
    if (d.reject) { const err = await S.reject(d.reject, document.getElementById('note').value); toast(err || 'Permintaan revisi dikirim', !!err); if (!err) render(); return; }
    if ('edit' in d) { modal = d.edit; return render(); }
    if ('close' in d) { modal = null; return render(); }
    if (d.delete && confirm('Hapus kelas ini?')) { const err = await S.deleteCourse(d.delete); toast(err || 'Kelas dihapus', !!err); return render(); }
    if ('print' in d) window.print();
  });

  document.addEventListener('submit', async e => {
    e.preventDefault();
    const f = e.target, v = Object.fromEntries(new FormData(f));
    if (f.dataset.form === 'login') return signIn(v.username, v.password);
    const min = s => { const [h, m] = s.split(':').map(Number); return h * 60 + m; };
    const data = { ...v, kode: v.kode.trim().toUpperCase(), kelas: v.kelas.trim().toUpperCase(), sks: +v.sks, kuota: +v.kuota, hari: +v.hari, mulai: min(v.mulai), selesai: min(v.selesai) };
    if (f.dataset.id) data.id = f.dataset.id;
    const err = await S.saveCourse(data);
    if (err) { f.querySelector('.error').textContent = err; return; }
    modal = null; toast('Kelas disimpan'); render();
  });

  document.addEventListener('input', e => {
    if (!('search' in e.target.dataset)) return;
    q = e.target.value; const pos = e.target.selectionStart;
    render();
    const s = document.querySelector('[data-search]'); s.focus(); s.setSelectionRange(pos, pos);
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && modal !== null) { modal = null; render(); } });
  addEventListener('hashchange', () => { modal = null; q = ''; render(); scrollTo(0, 0); });

  (async function boot() {
    try {
      const user = await S.restore();
      if (user) { me = user; await S.refresh(); }
    } catch (e) { me = null; }
    render();
  })();
})();
