# Desain Uji Sumatif SIAKAD pada VM yang Sama

## Tujuan
Mengumpulkan bukti untuk target proyek: beban 100/250/500 HTTP RPS, simulasi 1.000 VU, p95 ≤ 2 detik, error <1%, dan race condition kuota KRS.

## Pendekatan
Gunakan VM publik yang sekarang, dengan semua load dikirim dari Fedora. Tes dibagi agar metrik throughput tidak tercampur dengan login/penulisan KRS:

1. **HTTP rate test:** tiga run terpisah pada 100, 250, dan 500 total HTTP RPS untuk GET `/`, `/api/mata-kuliah`, dan `/health`; durasi 30 detik per run. Lanjut ke level berikutnya setelah memeriksa output dan VM.
2. **1.000 VU test:** 1.000 virtual users melakukan workload GET read-only selama 30 detik. Laporkan RPS aktual, p95, error, dan dropped iterations; VU count bukan jaminan RPS.
3. **KRS race test:** buat data uji terpisah (akun mahasiswa dan kelas khusus berkapasitas 1), login memakai JWT, lalu kirim request bersamaan ke `POST /api/krs/isi`. Lulus bila tepat satu request mendapat 201, request lain mendapat 409, dan `terisi` tidak melewati `kapasitas`. Hapus hanya data dengan prefix/run ID uji setelah pemeriksaan selesai.

Semua output JSON bertimestamp. Setiap run mencatat `base_url`, target, durasi, konfigurasi VM, p95, HTTP RPS aktual, failure rate, check rate, dropped iterations, dan metrik per endpoint. Threshold performa: p95 ≤ 2.000 ms dan HTTP failure <1%; respons 409 pada race test adalah hasil bisnis yang diharapkan, bukan HTTP failure untuk race check.

## Alternatif
- Hanya read-only 100/250/500 RPS: aman dari mutasi data, tetapi tidak menguji race condition KRS atau skenario 1.000 VU secara terpisah.
- Benchmark endpoint sintetis: aman dan repeatable, tetapi `BENCHMARK_ENABLED=false` di VM publik dan endpoint itu bukan alur KRS nyata.
- Pendekatan gabungan di atas (dipilih): meliputi metrik performa, 1.000 VU, dan race condition dengan akun/kelas disposable; lebih kompleks dan dapat membuat VM publik timeout/restart.

## Batasan dan risiko
- VM tetap satu instance Uvicorn, 2 vCPU, 1 GiB RAM. Variasi 1/2/4 instance pada laporan tidak dapat diuji pada konfigurasi sekarang; jangan menyebut worker sebagai instance.
- Run 250/500 RPS atau 1.000 VU dapat membuat domain tidak tersedia, OOM, swap pressure, atau PostgreSQL lambat. User menerima potensi downtime; tetap hentikan run bila proses load generator/SSH hilang atau DB menunjukkan kerusakan.
- KRS race test menulis database. Provisioning dan cleanup hanya boleh menyentuh entitas ber-prefix/run ID khusus; jangan truncate/reset database atau menghapus akun seed.
- Tes ini tidak boleh membuka PostgreSQL port publik atau menaruh JWT/password di JSON output.

## Kriteria selesai
- Script k6 menerima target total RPS dan VU count; mengukur GET per endpoint dan menyimpan summary JSON.
- Data uji disposable dapat dibuat/dihapus tanpa mengubah seed data.
- Local stub tests membuktikan request-rate distribution, expected 200/409 checks, threshold, serta JSON output.
- User menjalankan tahapan pada VM dari terminal Fedora; assistant tidak mengirim load ke domain publik.
