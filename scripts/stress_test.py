import asyncio
import aiohttp
import time

url_katalog = "http://127.0.0.1:8000/api/mata-kuliah"
url_krs = "http://127.0.0.1:8000/api/krs/isi"

async def make_request(session, sem, nim, id_kelas):
    async with sem:
        start_time = time.time()
        payload = {"nim": nim, "id_kelas": id_kelas}
        try:
            async with session.post(url_krs, json=payload) as response:
                status = response.status
                duration = time.time() - start_time
                return status, duration
        except Exception as e:
            return 500, time.time() - start_time

async def main():
    print("Memulai simulasi Stress Test (Target: 500+ Request)...")
    concurrency = 50
    total_requests = 500
    sem = asyncio.Semaphore(concurrency)

    async with aiohttp.ClientSession() as session:
        tasks = []
        start_global = time.time()
        for i in range(total_requests):
            nim = "2301001" if i % 2 == 0 else "2301002"
            id_kelas = "IF102-A" # Kelas dengan kapasitas besar untuk uji throughput
            tasks.append(make_request(session, sem, nim, id_kelas))
        
        results = await asyncio.gather(*tasks)
        total_time = time.time() - start_global

    success_201 = sum(1 for status, _ in results if status == 201)
    handled_409 = sum(1 for status, _ in results if status == 409)
    errors = sum(1 for status, _ in results if status not in [201, 409])
    latencies = [duration for _, duration in results]
    avg_latency = sum(latencies) / len(latencies) if latencies else 0
    rps = total_requests / total_time if total_time > 0 else 0

    print("\n" + "="*40)
    print("HASIL STRESS TEST (PoC SIMULASI)")
    print("="*40)
    print(f"Total Request        : {total_requests}")
    print(f"Waktu Eksekusi       : {total_time:.2f} detik")
    print(f"Throughput (RPS)     : {rps:.2f} req/sec")
    print(f"Rata-rata Latency    : {avg_latency*1000:.2f} ms")
    print(f"Sukses (201 Created) : {success_201}")
    print(f"Dicegah (409 Conflict/Full): {handled_409}")
    print(f"Error Lain           : {errors}")
    print("="*40)

if __name__ == "__main__":
    asyncio.run(main())
