(() => {
  const runButton = document.getElementById('run-benchmark');
  const status = document.getElementById('benchmark-results');
  const median = values => {
    const sorted = values.slice().sort((a, b) => a - b);
    const middle = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
  };

  async function callEndpoint(path, iterations) {
    const started = performance.now();
    const response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ iterations })
    });
    const elapsed = performance.now() - started;
    let payload = {};
    try { payload = await response.json(); } catch (e) {}
    if (!response.ok) {
      if (response.status === 404 && payload.detail === 'Benchmark tidak diaktifkan') {
        throw new Error('Benchmark tidak aktif. Set BENCHMARK_ENABLED=true hanya pada environment benchmark.');
      }
      throw new Error(payload.detail || `Endpoint gagal (${response.status})`);
    }
    return { elapsed, payload };
  }

  runButton.addEventListener('click', async () => {
    const iterationsInput = document.getElementById('iterations');
    const pairsInput = document.getElementById('pairs');
    const iterations = Number(iterationsInput.value);
    const pairs = Number(pairsInput.value);
    if (!Number.isInteger(iterations) || iterations < 1 || iterations > 1000 ||
        !Number.isInteger(pairs) || pairs < 1 || pairs > 20) {
      status.textContent = 'Iterasi harus 1–1000 dan jumlah pasangan harus 1–20.';
      return;
    }

    runButton.disabled = true;
    status.textContent = 'Benchmark sedang berjalan…';
    const samples = { mono: [], modular: [] };
    let monoErrors = 0;
    let modularErrors = 0;
    try {
      for (let i = 0; i < pairs; i += 1) {
        const order = i % 2 === 0
          ? [['mono', '/api/benchmark/monolithic'], ['modular', '/api/benchmark/modular']]
          : [['modular', '/api/benchmark/modular'], ['mono', '/api/benchmark/monolithic']];
        for (const [variant, path] of order) {
          try {
            const result = await callEndpoint(path, iterations);
            samples[variant].push(result.elapsed);
          } catch (error) {
            if (variant === 'mono') monoErrors += 1;
            else modularErrors += 1;
            status.textContent = error.message;
            if (error.message.includes('Benchmark tidak aktif')) return;
          }
        }
      }

      document.getElementById('mono-median').textContent = samples.mono.length
        ? `${median(samples.mono).toFixed(2)} ms` : '—';
      document.getElementById('modular-median').textContent = samples.modular.length
        ? `${median(samples.modular).toFixed(2)} ms` : '—';
      document.getElementById('mono-count').textContent = `${samples.mono.length} / ${monoErrors}`;
      document.getElementById('modular-count').textContent = `${samples.modular.length} / ${modularErrors}`;
      status.textContent = samples.mono.length + samples.modular.length
        ? `Selesai: ${pairs} pasangan, ${iterations} iterasi/request. Median mencakup browser dan jaringan; bukan metrik k6.`
        : 'Semua request gagal. Periksa API dan konfigurasi benchmark.';
    } finally {
      runButton.disabled = false;
    }
  });
})();
