// Part III.3 - Asynchronous blur: 4 horizontal bands on 4 CUDA streams, pinned host memory, so the
// copy of one band overlaps the kernel of another. Reuses the shared-memory kernel from optimized.cu.
// Build: nvcc -O3 -arch=sm_75 async.cu -o async      Run: ./async <roll> image.raw
#define NO_MAIN
#include "optimized.cu"

#define BANDS 4

int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s <roll> image.raw\n", argv[0]); return 1; }
    int n;
    uchar* h_in = read_image(argv[2], &n, true);  // pinned: required for truly async copies
    size_t bytes = (size_t)n * n;
    uchar *d_in, *d_out, *h_out;
    CHECK(cudaMallocHost(&h_out, bytes));
    CHECK(cudaMalloc(&d_in, bytes));
    CHECK(cudaMalloc(&d_out, bytes));
    cudaStream_t s[BANDS];
    for (int b = 0; b < BANDS; b++) CHECK(cudaStreamCreate(&s[b]));

    // copy band in (+2 halo rows each side) -> blur band -> copy band out, all on one stream per band.
    // Neighbouring bands copy their shared halo rows twice; the bytes are identical, so that is harmless.
    auto run = [&](bool overlap) {
        for (int b = 0; b < BANDS; b++) {
            int r0 = b * n / BANDS, r1 = (b + 1) * n / BANDS;
            int c0 = r0 - R < 0 ? 0 : r0 - R, c1 = r1 + R > n ? n : r1 + R;
            cudaStream_t st = overlap ? s[b] : 0;  // 0 = legacy default stream: everything serialises
            CHECK(cudaMemcpyAsync(d_in + (size_t)c0 * n, h_in + (size_t)c0 * n, (size_t)(c1 - c0) * n,
                                  cudaMemcpyHostToDevice, st));
            launch_shared(d_in, d_out, n, n, r0, r1, st);
            CHECK(cudaMemcpyAsync(h_out + (size_t)r0 * n, d_out + (size_t)r0 * n, (size_t)(r1 - r0) * n,
                                  cudaMemcpyDeviceToHost, st));
        }
    };

    // each timed run ends with a full sync, so one run's copies never overlap the next run's (latency, not throughput)
    float async_ms = time_ms([&] { run(true); CHECK(cudaDeviceSynchronize()); }, 10);   // total incl. transfers
    float serial_ms = time_ms([&] { run(false); CHECK(cudaDeviceSynchronize()); }, 10); // same work, no overlap
    float kernel_ms = time_ms([&] {                     // compute-only: the 4 band kernels, data resident
        for (int b = 0; b < BANDS; b++) launch_shared(d_in, d_out, n, n, b * n / BANDS, (b + 1) * n / BANDS);
    });

    run(true);
    CHECK(cudaDeviceSynchronize());
    verify(h_in, h_out, n, n);
    printf("serial (1 stream) total: %.3f ms | async (%d streams) total: %.3f ms | overlap saved %.1f%%\n",
           serial_ms, BANDS, async_ms, 100.0 * (serial_ms - async_ms) / serial_ms);
    write_metrics(argv[1], "async", n, kernel_ms, naive_ms() / kernel_ms, async_ms);
    return 0;
}
