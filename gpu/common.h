// Shared host helpers for the three blur versions: image I/O, CPU reference, timing, metrics JSON.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cuda_runtime.h>

#define R 2  // 5x5 box => radius 2
#define CHECK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { \
    fprintf(stderr, "CUDA error %s at %s:%d\n", cudaGetErrorString(e), __FILE__, __LINE__); exit(1); } } while (0)

typedef unsigned char uchar;

__host__ __device__ inline int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

// Reads a square raw 8-bit image; side length is derived from the file size.
static uchar* read_image(const char* path, int* side, bool pinned) {
    FILE* f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    *side = (int)llround(sqrt((double)n));
    if ((long)*side * *side != n) { fprintf(stderr, "%s is not a square image\n", path); exit(1); }
    uchar* buf;
    if (pinned) CHECK(cudaMallocHost(&buf, n)); else buf = (uchar*)malloc(n);
    if (fread(buf, 1, n, f) != (size_t)n) { fprintf(stderr, "short read\n"); exit(1); }
    fclose(f);
    return buf;
}

// CPU reference: clamp-to-edge 5x5 mean, rounded. Every GPU version must match it exactly.
static void cpu_blur(const uchar* in, uchar* out, int w, int h) {
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            int s = 0;
            for (int dy = -R; dy <= R; dy++)
                for (int dx = -R; dx <= R; dx++)
                    s += in[clampi(y + dy, 0, h - 1) * w + clampi(x + dx, 0, w - 1)];
            out[y * w + x] = (uchar)((s + 12) / 25);
        }
}

static void verify(const uchar* in, const uchar* gpu, int w, int h) {
    uchar* ref = (uchar*)malloc((size_t)w * h);
    cpu_blur(in, ref, w, h);
    long bad = 0;
    for (long i = 0; i < (long)w * h; i++) bad += ref[i] != gpu[i];
    free(ref);
    printf("verify vs CPU reference: %s (%ld mismatched pixels)\n", bad ? "FAIL" : "OK", bad);
    if (bad) exit(1);
}

// naive kernel_ms from kernel_metrics_naive.json (run naive first)
static double naive_ms() {
    FILE* f = fopen("kernel_metrics_naive.json", "r");
    if (!f) { fprintf(stderr, "run ./naive first (kernel_metrics_naive.json missing)\n"); exit(1); }
    char buf[1024] = {0};
    if (fread(buf, 1, sizeof buf - 1, f) == 0) buf[0] = 0;
    fclose(f);
    char* p = strstr(buf, "\"kernel_ms\":");
    return p ? atof(p + 12) : NAN;
}

static void write_metrics(const char* roll, const char* version, int side, double kernel_ms,
                          double speedup, double async_ms /* <0: omit */) {
    char name[64];
    snprintf(name, sizeof name, "kernel_metrics_%s.json", version);
    FILE* f = fopen(name, "w");
    fprintf(f, "{\n  \"roll\": \"%s\",\n  \"version\": \"%s\",\n  \"image_size\": \"%dx%d\",\n"
               "  \"gpu\": \"T4\",\n  \"kernel_ms\": %.3f,\n  \"speedup_vs_naive\": %.2f",
            roll, version, side, side, kernel_ms, speedup);
    if (async_ms >= 0) fprintf(f, ",\n  \"async_ms\": %.3f", async_ms);
    fprintf(f, "\n}\n");
    fclose(f);
    printf("wrote %s: kernel_ms=%.3f speedup_vs_naive=%.2f", name, kernel_ms, speedup);
    if (async_ms >= 0) printf(" async_ms=%.3f", async_ms);
    printf("\n");
}

// Average time of `iters` launches of fn() after one warm-up, measured with CUDA events.
template <typename F> static float time_ms(F fn, int iters = 20) {
    cudaEvent_t a, b;
    CHECK(cudaEventCreate(&a)); CHECK(cudaEventCreate(&b));
    fn();
    CHECK(cudaEventRecord(a));
    for (int i = 0; i < iters; i++) fn();
    CHECK(cudaEventRecord(b));
    CHECK(cudaEventSynchronize(b));
    CHECK(cudaGetLastError());
    float ms;
    CHECK(cudaEventElapsedTime(&ms, a, b));
    return ms / iters;
}
