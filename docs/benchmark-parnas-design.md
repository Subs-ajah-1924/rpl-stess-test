# Desain Benchmark Modularitas Parnas

## Tujuan
Bandingkan performa endpoint backend monolitik dan endpoint modular pada workload identik, agar efek struktur kode terlihat tanpa mengubah hasil fungsional.

## Pendekatan
- Dipilih: dua endpoint benchmark (`POST /api/benchmark/monolithic` dan `POST /api/benchmark/modular`) plus satu halaman `/benchmark` dan skrip k6.
- Alternatif ditolak: dua halaman UI tanpa endpoint pembanding karena itu terutama mengukur render browser; sengaja membuat baseline lambat ditolak karena hasil tidak adil.

## Desain
- Kedua endpoint memakai input, dataset benchmark read-only, query PostgreSQL, algoritme, dan response schema yang sama.
- Endpoint monolithic menaruh alur pada satu handler; endpoint modular membagi alur ke modul dengan tanggung jawab terpisah sesuai information hiding Parnas.
- Benchmark tidak mengubah data KRS/kuota. Akses dibatasi untuk environment benchmark dan memakai dataset terisolasi.
- Halaman `/benchmark` menjalankan request berpasangan dan menampilkan hasil, tetapi angka utama berasal dari k6 eksternal.
- k6 mengukur RPS, p95 latency, error rate; hasil menyertakan environment, versi commit, jumlah worker, durasi, dan konfigurasi DB.
- Klaim dibatasi: hasil mengukur overhead struktur pada workload ini, bukan bukti bahwa modularitas secara umum mempercepat sistem. Teori Parnas berfokus pada information hiding dan kemudahan perubahan.

## Non-goals
- Tidak mengubah endpoint KRS produksi atau melemahkan otorisasi.
- Tidak mengklaim hasil stress test 500 RPS sebelum benar-benar diuji pada environment target.
- Tidak membuat baseline sengaja tidak efisien.

## Kriteria selesai
- Kedua endpoint menghasilkan response setara untuk input sama.
- Tes membuktikan kesetaraan dan tidak ada efek samping pada tabel KRS/kuota.
- Halaman menampilkan metrik k6 dan konteks environment; skrip dapat dijalankan dari mesin eksternal.
