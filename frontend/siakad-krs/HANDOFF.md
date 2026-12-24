# SIAKAD Nusantara — panduan untuk agent / developer

Web simulasi pengisian KRS. HTML, CSS, JavaScript polos, tanpa build. Buka `index.html` di browser.

## Akun simulasi
| Peran | Username | Password |
|---|---|---|
| Mahasiswa | 2310512001 (juga 2310512014, 2310512027) | mahasiswa123 |
| Dosen wali | dosen | dosen123 |
| Admin | admin | admin123 |

Data tersimpan di localStorage (`siakad-krs-v1`). Reset: jalankan `Store.reset()` di console lalu muat ulang.

## Struktur
- `js/data.js`  data dummy
- `js/store.js` data + aturan bisnis (satu-satunya tempat mengubah data)
- `js/app.js`   router hash + tampilan
- `css/style.css` design token di `:root`; `css/fonts.css` font tertanam

## Layar
| Route | Peran | Isi |
|---|---|---|
| (belum login) | semua | Login |
| #/beranda | mahasiswa | Status KRS, IPK, kelas dipilih |
| #/katalog | mahasiswa | Daftar mata kuliah |
| #/krs | mahasiswa | Isi/edit KRS + jadwal mingguan |
| #/cetak | mahasiswa | Lembar KRS |
| #/validasi | dosen | Daftar mahasiswa perwalian |
| #/periksa/:id | dosen | Setujui / minta revisi |
| #/matakuliah | admin | Tambah, ubah, hapus kelas |

## Aturan bisnis
1. Status KRS: draf -> diajukan -> disetujui, atau diajukan -> revisi -> diajukan.
2. KRS terkunci saat diajukan atau disetujui. Cetak hanya saat disetujui.
3. Batas SKS dari IPS: >=3.00 = 24; >=2.50 = 21; lainnya 18.
4. Ditolak bila: kelas penuh, jadwal bentrok, mata kuliah sama sudah diambil, atau melebihi batas SKS.
5. Kuota terpakai saat disetujui. Revisi wajib disertai catatan.
6. Kelas yang ada di KRS mahasiswa tidak bisa dihapus.

## Design token
Warna: ink #16233F, primary #2A45C4, gold #F2B705, bg #F3F5F9, line #DDE2EC, ok #17704A, warn #8A5A00, bad #B3261E.
Font: Plus Jakarta Sans 400-800. Radius 6/10 px. Sidebar 232 px. Breakpoint 1100 px dan 760 px.

## Tahap lanjut (belum ada)
Ini simulasi sisi klien: password ada di kode dan tidak aman untuk produksi.
Usulan API untuk PoC uji beban:
- `POST /api/login`
- `GET /api/courses`
- `POST /api/krs/items` {courseId}  — cek aturan 3-4
- `POST /api/krs/submit`
- `POST /api/krs/:studentId/approve` | `/reject` {catatan}
- `POST|PUT|DELETE /api/courses[/:id]`

Untuk mencegah race condition kuota, gunakan update atomik dalam transaksi:
`UPDATE kelas SET terisi = terisi + 1 WHERE id = ? AND terisi < kuota` — 0 baris berubah berarti penuh.
