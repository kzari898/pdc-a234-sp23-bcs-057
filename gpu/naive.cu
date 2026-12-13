// Part III.1 - Naive 5x5 box blur: one thread per output pixel, 25 reads straight from global memory.
// Build: nvcc -O3 -arch=sm_75 naive.cu -o naive      Run: ./naive <roll> image.raw
#include "common.h"

__global__ void blur_naive(const uchar* in, uchar* out, int w, int h) {
    int x = blockIdx.x * blockDim.x + threadIdx.x;
    int y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= w || y >= h) return;
    int s = 0;
    for (int dy = -R; dy <= R; dy++)
        for (int dx = -R; dx <= R; dx++)
            s += in[clampi(y + dy, 0, h - 1) * w + clampi(x + dx, 0, w - 1)];
    out[y * w + x] = (uchar)((s + 12) / 25);
}

int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s <roll> image.raw\n", argv[0]); return 1; }
    int n;
    uchar* h_in = read_image(argv[2], &n, false);
    size_t bytes = (size_t)n * n;
    uchar *d_in, *d_out, *h_out = (uchar*)malloc(bytes);
    CHECK(cudaMalloc(&d_in, bytes));
    CHECK(cudaMalloc(&d_out, bytes));
    CHECK(cudaMemcpy(d_in, h_in, bytes, cudaMemcpyHostToDevice));

    dim3 block(16, 16), grid((n + 15) / 16, (n + 15) / 16);
    float ms = time_ms([&] { blur_naive<<<grid, block>>>(d_in, d_out, n, n); });

    CHECK(cudaMemcpy(h_out, d_out, bytes, cudaMemcpyDeviceToHost));
    verify(h_in, h_out, n, n);
    write_metrics(argv[1], "naive", n, ms, 1.0, -1);
    return 0;
}
