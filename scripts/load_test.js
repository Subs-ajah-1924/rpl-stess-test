import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '10s', target: 50 },
    { duration: '30s', target: 500 }, // Simulasi 500 concurrent users / RPS
    { duration: '10s', target: 0 },
  ],
};

export default function () {
  // 1. Test GET mata kuliah
  let resKatalog = http.get('http://127.0.0.1:8000/api/mata-kuliah');
  check(resKatalog, { 'katalog status 200': (r) => r.status === 200 });

  // 2. Test POST ambil KRS
  let payload = JSON.stringify({
    nim: '2301001',
    id_kelas: 'IF102-A', // menggunakan kelas dengan kapasitas besar (30) agar sukses
  });

  let params = {
    headers: { 'Content-Type': 'application/json' },
  };

  let resKrs = http.post('http://127.0.0.1:8000/api/krs/isi', payload, params);
  check(resKrs, {
    'krs status 201 or 409': (r) => r.status === 201 || r.status === 409,
  });

  sleep(0.05);
}
