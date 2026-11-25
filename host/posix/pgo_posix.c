/* (raiders, T22) Profile-guided builds on Linux (RX_PGO=gen, nx2/build.py): host/pgo_rt.c's HOS_PGO contract on compiler-rt's
   own profile runtime. pgo_rt.c places its counter bounds in COFF sections with __declspec(allocate), which an ELF build
   cannot compile, and on ELF clang puts the counters in __llvm_prf_cnts/__llvm_prf_data/__llvm_prf_names anyway. The Linux
   link passes -fprofile-instr-generate, so clang links libclang_rt.profile.a (the toolchain's, LLVM 23 here), which knows its
   sections and writes the raw format its own llvm-profdata reads.
   HOS_PGO=<path>: every 500 ms, if <path>.reset exists the counters are cleared, and if <path>.dump exists they are written to
   <path>; each file is deleted when done. So a run can leave out the loading. The at-exit write that compiler-rt does on its
   own goes to <path>.exit, so it never replaces a dump.
   HOS_PGO is looked for before main (the thread starts in a constructor), so before longshot_env.txt is read: in the process's
   environment, else on a HOS_PGO= line of the file HOS_ENV_FILE names (scripts/deck/run.sh passes every switch that way). */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

void __llvm_profile_set_filename(const char *name);
int __llvm_profile_write_file(void);
void __llvm_profile_reset_counters(void);

static char pgo_path[4096];

/* HOS_PGO from the environment, else from the env file's HOS_PGO= line (the last one wins, as the loader's setenv does) */
int hos_pgo_path(char *out, size_t cap) {
    const char *e = getenv("HOS_PGO");
    if (e && *e) return snprintf(out, cap, "%s", e) < (int)cap;
    const char *file = getenv("HOS_ENV_FILE");
    FILE *f = file && *file ? fopen(file, "r") : NULL;
    if (!f) return 0;
    char line[16384];
    int found = 0;
    while (fgets(line, sizeof line, f)) {
        char *s = line;
        while (*s == ' ' || *s == '\t') s++;
        if (strncmp(s, "HOS_PGO=", 8)) continue;
        s += 8;
        size_t n = strlen(s);
        while (n && (s[n - 1] == '\n' || s[n - 1] == '\r' || s[n - 1] == ' ' || s[n - 1] == '\t')) s[--n] = 0;
        if (n && n < cap) memcpy(out, s, n + 1), found = 1;
    }
    fclose(f);
    return found;
}

static void *pgo_thread(void *arg) {
    (void)arg;
    char dump[4200], reset[4200], at_exit[4200];
    snprintf(dump, sizeof dump, "%s.dump", pgo_path);
    snprintf(reset, sizeof reset, "%s.reset", pgo_path);
    snprintf(at_exit, sizeof at_exit, "%s.exit", pgo_path);
    for (;;) {
        usleep(500 * 1000);
        if (!access(reset, F_OK)) {
            __llvm_profile_reset_counters();
            unlink(reset);
        }
        if (!access(dump, F_OK)) {
            __llvm_profile_set_filename(pgo_path);
            const int r = __llvm_profile_write_file();
            __llvm_profile_set_filename(at_exit);
            unlink(dump);
            fprintf(stderr, "pgo: counters written to %s (%s)\n", pgo_path, r ? "failed" : "ok");
        }
    }
    return NULL;
}

__attribute__((constructor)) static void pgo_start(void) {
    if (!hos_pgo_path(pgo_path, sizeof pgo_path)) return;
    char at_exit[4200];
    snprintf(at_exit, sizeof at_exit, "%s.exit", pgo_path);
    __llvm_profile_set_filename(at_exit);
    pthread_t t;
    if (!pthread_create(&t, NULL, pgo_thread, NULL)) pthread_detach(t);
}
