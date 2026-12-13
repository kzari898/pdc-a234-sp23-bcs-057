// Part III.2 - Shared-memory 5x5 box blur.
// Each block loads its (TY+4)x(TX+4) input tile ONCE into shared memory with coalesced reads
// (consecutive threads -> consecutive bytes), so the 25 overlapping neighbour reads per pixel hit
// shared memory instead of global. The 5x5 sum is then done as a 5-wide row sum followed by a
// 5-tall column sum over shared memory: the same integer result, 10 shared reads instead of 25.
// Build: nvcc -O3 -arch=sm_75 -Xptxas -v optimized.cu -o optimized   Run: ./optimized <roll> image.raw
#include "common.h"

#define TX 32  // a warp spans one tile row: coalesced 32-byte global loads
#define TY 16

// y0..y1: the rows of output this launch computes (whole image, or one band for async.cu);
// h is always the full image height, so halo rows clamp at the real image edge.
__global__ void __launch_bounds__(TX * TY)
blur_shared(const uchar* __restrict__ in, uchar* __restrict__ out, int w, int h, int y0, int y1) {
    __shared__ uchar tile[TY + 2 * R][TX + 2 * R];
    __shared__ unsigned short rowsum[TY + 2 * R][TX];
    int tx = threadIdx.x, ty = threadIdx.y, t = ty * TX + tx;
    int bx = blockIdx.x * TX, by = y0 + blockIdx.y * TY;

    for (int i = t; i < (TY + 2 * R) * (TX + 2 * R); i += TX * TY) {
        int ly = i / (TX + 2 * R), lx = i % (TX + 2 * R);
        tile[ly][lx] = in[clampi(by + ly - R, 0, h - 1) * w + clampi(bx + lx - R, 0, w - 1)];
    }
    __syncthreads();

    for (int ly = ty; ly < TY + 2 * R; ly += TY) {
        int s = 0;
        for (int k = 0; k <= 2 * R; k++) s += tile[ly][tx + k];
        rowsum[ly][tx] = (unsigned short)s;
    }
    __syncthreads();

    int x = bx + tx, y = by + ty;
    if (x < w && y < y1) {
        int s = 0;
        for (int k = 0; k <= 2 * R; k++) s += rowsum[ty + k][tx];
        out[y * w + x] = (uchar)((s + 12) / 25);
    }
}

static void launch_shared(const uchar* in, uchar* out, int w, int h, int y0, int y1, cudaStream_t st = 0) {
    dim3 block(TX, TY), grid((w + TX - 1) / TX, (y1 - y0 + TY - 1) / TY);
    blur_shared<<<grid, block, 0, st>>>(in, out, w, h, y0, y1);
}

#ifndef NO_MAIN
int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s <roll> image.raw\n", argv[0]); return 1; }
    int n;
    uchar* h_in = read_image(argv[2], &n, false);
    size_t bytes = (size_t)n * n;
    uchar *d_in, *d_out, *h_out = (uchar*)malloc(bytes);
    CHECK(cudaMalloc(&d_in, bytes));
    CHECK(cudaMalloc(&d_out, bytes));
    CHECK(cudaMemcpy(d_in, h_in, bytes, cudaMemcpyHostToDevice));

    float ms = time_ms([&] { launch_shared(d_in, d_out, n, n, 0, n); });

    CHECK(cudaMemcpy(h_out, d_out, bytes, cudaMemcpyDeviceToHost));
    verify(h_in, h_out, n, n);
    write_metrics(argv[1], "optimized", n, ms, naive_ms() / ms, -1);
    return 0;
}
#endif
