// Execute the repository's wet CUDA kernel serially on the host for auditing.
// Include path is supplied on the compiler command line via WET_ASSEMBLY_SOURCE.
struct Dim { int x; };
static Dim blockIdx, blockDim, threadIdx;
#define __device__
#define __global__
#include WET_ASSEMBLY_SOURCE
#undef __global__
#undef __device__

extern "C" void wet_cpu(
    int n, int m, double invdt, const int *ia, const int *ja, const int *jas,
    const double *cl1, const double *cl2, const double *width,
    const double *top, const double *bot, const double *area,
    const double *k, const double *ss, const double *sy,
    const double *sat, const double *old, const double *head,
    const int *ib, double *out) {
    blockDim.x = 128;
    for (int base = 0; base < n; base += 128) {
        blockIdx.x = base / 128;
        for (int thread = 0; thread < 128; ++thread) {
            threadIdx.x = thread;
            wet(n, m, invdt, ia, ja, jas, cl1, cl2, width, top, bot, area,
                k, ss, sy, sat, old, head, ib, out);
        }
    }
}
