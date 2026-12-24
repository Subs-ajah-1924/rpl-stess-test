// Lapisan data + aturan bisnis. Semua data berasal dari REST API backend
// (autentikasi JWT); tidak ada lagi penyimpanan data di localStorage.
window.Store = (() => {
  const TOKEN_KEY = 'siakad-token';
  const HARI = (window.APP_CONFIG && window.APP_CONFIG.hari) || ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat'];
  const clone = o => JSON.parse(JSON.stringify(o));
  const emptyDb = () => ({
    semester: clone(window.APP_CONFIG.semester),
    users: [],
    courses: [],
    krs: {}
  });
  let db = emptyDb();
  let me = null;
  let token = null;
  try { token = localStorage.getItem(TOKEN_KEY); } catch (e) {}

  const saveToken = () => { try { token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY); } catch (e) {} };

  async function api(path, { method = 'GET', body, auth = true } = {}) {
    const headers = {};
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (auth && token) headers.Authorization = 'Bearer ' + token;
    let res;
    try {
      res = await fetch(path, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined
      });
    } catch (e) {
      const err = new Error('Tidak dapat terhubung ke server');
      err.status = 0;
      throw err;
    }
    let data = null;
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      const detail = data && data.detail;
      const msg = typeof detail === 'string' ? detail : `Permintaan gagal (${res.status})`;
      const err = new Error(msg);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  const upsertUser = u => {
    if (!u) return;
    const idx = db.users.findIndex(x => x.id === u.id);
    if (idx >= 0) db.users[idx] = { ...db.users[idx], ...u };
    else db.users.push(u);
  };

  function formatTanggal(iso) {
    if (!iso) return '';
    const d = new Date(iso.length <= 10 ? iso + 'T00:00:00' : iso);
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' });
  }

  function normalizeUser(u) {
    const out = {
      id: u.id,
      role: u.role,
      username: u.username || u.id,
      nama: u.nama || '',
      prodi: u.prodi || '',
      semester: u.semester || 0,
      ips: u.ips ?? 0,
      ipk: u.ipk ?? 0,
      dosenWali: u.dosen_wali ? u.dosen_wali.id : (u.dosenWali || null)
    };
    if (u.role === 'mahasiswa') out.nim = u.nim || u.id;
    if (u.dosen_wali) out.dosenWaliNama = u.dosen_wali.nama || '';
    return out;
  }

  function normalizeCourse(c) {
    let hari = c.hari_index;
    if (hari === undefined || hari === null) {
      hari = typeof c.hari === 'number' ? c.hari : HARI.findIndex(h => h.toLowerCase() === String(c.hari || '').toLowerCase());
      if (hari < 0) hari = 0;
    }
    return {
      id: c.id_kelas || c.id,
      id_kelas: c.id_kelas || c.id,
      kode: c.kode || '',
      kelas: c.kelas || '',
      nama: c.nama,
      sks: c.sks,
      smt: c.smt ?? 0,
      hari,
      mulai: c.mulai,
      selesai: c.selesai,
      ruang: c.ruang || '',
      dosen: c.dosen || '',
      kuota: c.kapasitas ?? c.kuota ?? 0,
      terisi: c.terisi ?? 0
    };
  }

  function normalizeKrs(data) {
    const raw = data.items || (data.daftar_kelas || []).map(k => k.id_kelas || k.id);
    return {
      status: data.status || 'draf',
      items: raw.slice(),
      catatan: data.catatan || '',
      tanggal: formatTanggal(data.tanggal)
    };
  }

  function applyProfile(profile) {
    me = normalizeUser(profile);
    if (profile.dosen_wali) {
      upsertUser(normalizeUser({ id: profile.dosen_wali.id, role: 'dosen', nama: profile.dosen_wali.nama }));
    }
    upsertUser(me);
    return me;
  }

  const user = id => db.users.find(u => u.id === id);
  const course = id => db.courses.find(c => c.id === id);
  const krs = uid => db.krs[uid] || (db.krs[uid] = { status: 'draf', items: [], catatan: '', tanggal: '' });
  const list = uid => krs(uid).items.map(course).filter(Boolean);
  const totalSks = uid => list(uid).reduce((a, c) => a + c.sks, 0);
  const maxSks = u => (u && u.ips >= 3 ? 24 : u && u.ips >= 2.5 ? 21 : 18);
  const clash = (a, b) => a.hari === b.hari && a.mulai < b.selesai && b.mulai < a.selesai;
  const locked = uid => ['diajukan', 'disetujui'].includes(krs(uid).status);

  // null = boleh diambil, string = alasan ditolak (pre-check UI; server tetap otoritatif)
  function blocker(uid, cid) {
    const c = course(cid), mine = list(uid), u = user(uid);
    if (!c) return 'Kelas tidak ditemukan';
    if (locked(uid)) return 'KRS sedang dikunci';
    if (mine.some(x => x.kode === c.kode)) return 'Kelas lain sudah diambil';
    if (c.terisi >= c.kuota) return 'Kelas penuh';
    const b = mine.find(x => clash(x, c));
    if (b) return 'Bentrok dengan ' + b.nama;
    if (u && totalSks(uid) + c.sks > maxSks(u)) return 'Melebihi batas SKS';
    return null;
  }

  async function refresh() {
    db.semester = clone(window.APP_CONFIG.semester);
    const courses = await api('/api/mata-kuliah', { auth: false });
    db.courses = courses.map(normalizeCourse);
    if (!me) return;

    if (me.role === 'mahasiswa') {
      const data = await api('/api/krs/cetak/' + encodeURIComponent(me.nim));
      db.krs[me.id] = normalizeKrs(data);
      upsertUser(me);
    } else if (me.role === 'dosen') {
      const rows = await api('/api/validasi/mahasiswa');
      const dosen = user(me.id) || me;
      db.users = [dosen];
      db.krs = {};
      rows.forEach(row => {
        const u = normalizeUser({
          id: row.nim, role: 'mahasiswa', nama: row.nama, nim: row.nim,
          prodi: row.prodi, semester: row.semester, ips: row.ips, ipk: row.ipk,
          dosen_wali: { id: me.id, nama: me.nama }
        });
        db.users.push(u);
        db.krs[row.nim] = normalizeKrs(row.krs);
      });
    } else if (me.role === 'admin') {
      db.users = [me];
      db.krs = {};
    }
  }

  return {
    db: () => db,
    current: () => me,
    user, course, krs, list, totalSks, maxSks, blocker, locked,
    refresh,

    async login(username, password) {
      try {
        const res = await api('/api/auth/login', {
          method: 'POST',
          auth: false,
          body: { id_user: username.trim(), password }
        });
        token = res.access_token;
        saveToken();
        db = emptyDb();
        applyProfile(res.user);
        await refresh();
        return me;
      } catch (e) {
        if (e.status === 401) return null;
        throw e;
      }
    },

    async restore() {
      if (!token) return null;
      try {
        const res = await api('/api/auth/me');
        db = emptyDb();
        applyProfile(res.user);
        return me;
      } catch (e) {
        if (e.status === 401) {
          token = null;
          saveToken();
          me = null;
          db = emptyDb();
          return null;
        }
        throw e;
      }
    },

    logout() {
      token = null;
      saveToken();
      me = null;
      db = emptyDb();
    },

    async add(uid, cid) {
      const why = blocker(uid, cid);
      if (why) return why;
      try {
        await api('/api/krs/isi', { method: 'POST', body: { nim: uid, id_kelas: cid } });
        await refresh();
        return null;
      } catch (e) {
        await refresh().catch(() => {});
        return e.message;
      }
    },

    async remove(uid, cid) {
      try {
        const qs = new URLSearchParams({ nim: uid, id_kelas: cid });
        await api('/api/krs/batal?' + qs.toString(), { method: 'DELETE' });
        await refresh();
      } catch (e) {
        await refresh().catch(() => {});
      }
    },

    async submit(uid) {
      const k = krs(uid);
      if (!k.items.length) return 'Ambil minimal satu mata kuliah';
      if (locked(uid)) return 'KRS sedang dikunci';
      try {
        await api('/api/krs/ajukan', { method: 'POST', body: { nim: uid } });
        await refresh();
        return null;
      } catch (e) {
        await refresh().catch(() => {});
        return e.message;
      }
    },

    async approve(uid) {
      try {
        await api('/api/krs/validasi', { method: 'POST', body: { nim: uid, status: true } });
        await refresh();
        return null;
      } catch (e) {
        await refresh().catch(() => {});
        return e.message;
      }
    },

    async reject(uid, note) {
      if (!note.trim()) return 'Tulis catatan agar mahasiswa tahu apa yang perlu diperbaiki';
      try {
        await api('/api/krs/validasi', { method: 'POST', body: { nim: uid, status: false, catatan: note.trim() } });
        await refresh();
        return null;
      } catch (e) {
        await refresh().catch(() => {});
        return e.message;
      }
    },

    async saveCourse(data) {
      if (data.selesai <= data.mulai) return 'Jam selesai harus setelah jam mulai';
      if (db.courses.some(c => (!data.id || c.id !== data.id) && c.kode === data.kode && c.kelas === data.kelas))
        return `Kelas ${data.kelas} untuk ${data.kode} sudah ada`;
      const existing = data.id ? course(data.id) : null;
      const payload = {
        id_kelas: existing ? existing.id : `${data.kode}-${data.kelas}`,
        kode: data.kode,
        kelas: data.kelas,
        nama: data.nama,
        sks: data.sks,
        kapasitas: data.kuota,
        smt: existing ? existing.smt : 6,
        hari: HARI[data.hari] || 'Senin',
        mulai: data.mulai,
        selesai: data.selesai,
        ruang: data.ruang,
        dosen: data.dosen
      };
      try {
        if (existing) {
          await api('/api/admin/mata-kuliah/' + encodeURIComponent(existing.id), { method: 'PUT', body: payload });
        } else {
          await api('/api/admin/mata-kuliah', { method: 'POST', body: payload });
        }
        await refresh();
        return null;
      } catch (e) {
        return e.message;
      }
    },

    async deleteCourse(id) {
      try {
        await api('/api/admin/mata-kuliah/' + encodeURIComponent(id), { method: 'DELETE' });
        await refresh();
        return null;
      } catch (e) {
        return e.message;
      }
    }
  };
})();
