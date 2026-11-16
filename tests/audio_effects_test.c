/* (raiders, T18) Authored mix buffers and effect objects around the actual effect code of host/nn_audio.c
   (tests/test_audio_effects.py cuts it out). No audio device, thread or game is used. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uint64_t x[32]; uint64_t vreg[32][2]; } Ctx;
static _Alignas(8) uint8_t guest[4096];
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
static void *guest_ptr(uint64_t address) { CHECK(address < sizeof guest); return guest + address; }
#define GP(a) guest_ptr(a)
#define G64(a) (*(uint64_t *)GP(a))
#define G32(a) (*(uint32_t *)GP(a))
#define ARG(n) (c->x[n])
#define RET(v) (c->x[0] = (uint64_t)(v))
#define HLE(sym) void imp_##sym(Ctx *c)
#define AUT(...) ((void)0)

static int lock_depth;
static void au_lock(void) { CHECK(lock_depth++ == 0); }
static void au_unlock(void) { CHECK(--lock_depth == 0); }
static const char *fixture_getenv(const char *name) { (void)name; return NULL; }
#define getenv fixture_getenv
static uint64_t event_key;
static void hos_system_event_init(uint64_t key, int autoclear) { (void)autoclear; event_key = key; }

#include "actual_audio_effects.inc"

/* guest objects: the game's effect structs (our handle in their first word), parameters, channel maps */
enum { CONFIG = 0x10, MIX0 = 0x40, OBJ = 0x100, PARAM = 0x400, MAP_IN = 0x500, MAP_OUT = 0x510, SPLIT = 0x600 };
static Ctx ctx;
static Ctx *call(void) { memset(&ctx, 0, sizeof ctx); return &ctx; }
static void set_float(Ctx *c, float f) { memcpy(&c->vreg[0][0], &f, 4); }
static float got_float(const Ctx *c) { float f; memcpy(&f, &c->vreg[0][0], 4); return f; }
static uint64_t obj(int i) { return OBJ + 16 * (uint64_t)i; }

#define ADD_DELAY imp__ZN2nn5audio8AddDelayEPNS0_19AudioRendererConfigEPNS0_9DelayTypeEPvmPNS0_10SubMixTypeENS_8TimeSpanEi
#define REMOVE_DELAY imp__ZN2nn5audio11RemoveDelayEPNS0_19AudioRendererConfigEPNS0_9DelayTypeEPNS0_10SubMixTypeE
#define ADD_BIQUAD imp__ZN2nn5audio15AddBiquadFilterEPNS0_19AudioRendererConfigEPNS0_16BiquadFilterTypeEPNS0_10SubMixTypeE
#define ADD_REVERB imp__ZN2nn5audio14AddI3dl2ReverbEPNS0_19AudioRendererConfigEPNS0_15I3dl2ReverbTypeEPvmPNS0_10SubMixTypeEi
#define REMOVE_REVERB imp__ZN2nn5audio17RemoveI3dl2ReverbEPNS0_19AudioRendererConfigEPNS0_15I3dl2ReverbTypeEPNS0_10SubMixTypeE

static void reset(void) {
    memset(guest, 0, sizeof guest);
    memset(mixes, 0, sizeof mixes);
    memset(splitters, 0, sizeof splitters);
    memset(reverbs, 0, sizeof reverbs);
    for (int i = 0; i < MAX_DELAYS; i++) free(delays[i].line);
    memset(delays, 0, sizeof delays);
    memset(biquads, 0, sizeof biquads);
    memset(auxes, 0, sizeof auxes);
    ncmds = 0;
    mixes[0].used = 1, mixes[0].buffers = 2, mixes[0].volume = 1.0f;
    put_handle(MIX0, K_MIX, 0);
}
static void synthetic(void) {   /* an authored buffer: a ramp and a sine-like pattern */
    for (int i = 0; i < FRAME; i++) {
        mixes[0].buf[0][i] = (float)(i % 37) / 37.0f - 0.5f;
        mixes[0].buf[1][i] = (float)((i * 7) % 23) / 46.0f;
    }
}
static void add_delay_at(int i, int64_t max_ns, int channels) {
    Ctx *c = call();
    c->x[0] = CONFIG, c->x[1] = obj(i), c->x[2] = 0x1234, c->x[3] = 0x100, c->x[4] = MIX0, c->x[5] = (uint64_t)max_ns,
    c->x[6] = (uint64_t)channels;
    ADD_DELAY(c);
    CHECK(c->x[0] == 0);   /* (the game checks Result 0) */
}
static void delay_float(void (*setter)(Ctx *), int i, float v) {
    Ctx *c = call();
    c->x[0] = obj(i);
    set_float(c, v);
    setter(c);
}
static void enable(void (*setter)(Ctx *), int i, int on) {
    Ctx *c = call();
    c->x[0] = obj(i), c->x[1] = (uint64_t)on;
    setter(c);
}
static uint64_t ask(void (*getter)(Ctx *), int i) {
    Ctx *c = call();
    c->x[0] = obj(i);
    getter(c);
    return c->x[0];
}
static void map(void (*setter)(Ctx *), int i, const int8_t *in, const int8_t *out, int n) {
    memcpy(GP(MAP_IN), in, (size_t)n);
    memcpy(GP(MAP_OUT), out, (size_t)n);
    Ctx *c = call();
    c->x[0] = obj(i), c->x[1] = MAP_IN, c->x[2] = MAP_OUT, c->x[3] = (uint64_t)n;
    setter(c);
}
static void biquad_param(int i, int on, float b0, float b1, float b2, float a1, float a2) {
    uint8_t p[24];
    memset(p, 0xa5, sizeof p);
    p[0] = (uint8_t)on;
    const float v[5] = {b0, b1, b2, a1, a2};
    memcpy(p + 4, v, sizeof v);
    memcpy(GP(PARAM), p, sizeof p);
    Ctx *c = call();
    c->x[0] = obj(i), c->x[1] = PARAM;
    imp__ZN2nn5audio24SetBiquadFilterParameterEPNS0_16BiquadFilterTypeERKNS0_22TBiquadFilterParameterIfEE(c);
}
static void add_biquad_at(int i) {
    Ctx *c = call();
    c->x[0] = CONFIG, c->x[1] = obj(i), c->x[2] = MIX0;
    ADD_BIQUAD(c);
    CHECK(c->x[0] == 0);
}

/* A bypassed effect (disabled, or a biquad whose parameter is off, or aux) leaves the buffers bit for bit. */
static void bypass(void) {
    reset();
    add_delay_at(0, 100000000, 2);
    add_biquad_at(1);
    Ctx *c = call();
    c->x[0] = CONFIG, c->x[1] = obj(2), c->x[2] = MIX0;
    imp__ZN2nn5audio6AddAuxEPNS0_19AudioRendererConfigEPNS0_7AuxTypeEPNS0_10SubMixTypeEPvS7_m(c);
    enable(imp__ZN2nn5audio13SetAuxEnabledEPNS0_7AuxTypeEb, 2, 1);
    CHECK(ask(imp__ZN2nn5audio12IsAuxEnabledEPKNS0_7AuxTypeE, 2) == 1);
    const int8_t id[2] = {0, 1};
    map(imp__ZN2nn5audio26SetBiquadFilterInputOutputEPNS0_16BiquadFilterTypeEPKaS4_i, 1, id, id, 2);
    biquad_param(1, 0, 0.5f, 0.1f, 0.0f, 0.2f, 0.0f);   /* (parameter off) */
    enable(imp__ZN2nn5audio22SetBiquadFilterEnabledEPNS0_16BiquadFilterTypeEb, 1, 1);
    float before[2][FRAME];
    for (int frame = 0; frame < 4; frame++) {
        synthetic();
        memcpy(before, mixes[0].buf, sizeof before);
        effects_frame(0);
        CHECK(!memcmp(before, mixes[0].buf, sizeof before));
    }
    /* the biquad's parameter on, the effect disabled: still unchanged */
    biquad_param(1, 1, 0.5f, 0.0f, 0.0f, 0.0f, 0.0f);
    enable(imp__ZN2nn5audio22SetBiquadFilterEnabledEPNS0_16BiquadFilterTypeEb, 1, 0);
    CHECK(ask(imp__ZN2nn5audio21IsBiquadFilterEnabledEPKNS0_16BiquadFilterTypeE, 1) == 0);
    synthetic();
    memcpy(before, mixes[0].buf, sizeof before);
    effects_frame(0);
    CHECK(!memcmp(before, mixes[0].buf, sizeof before));
    /* a disabled delay from buffer 0 to buffer 1 copies it */
    const int8_t in[1] = {0}, out[1] = {1};
    map(imp__ZN2nn5audio19SetDelayInputOutputEPNS0_9DelayTypeEPKaS4_i, 0, in, out, 1);
    synthetic();
    memcpy(before, mixes[0].buf, sizeof before);
    effects_frame(0);
    CHECK(!memcmp(before[0], mixes[0].buf[0], sizeof before[0]) && !memcmp(before[0], mixes[0].buf[1], sizeof before[0]));
}

/* An enabled delay: an impulse comes back after the delay time, again x feedback x 0.98 one delay later. */
static void delay_echo(void) {
    reset();
    add_delay_at(0, 200000000, 1);   /* (at most 200 ms) */
    CHECK(ask(imp__ZN2nn5audio12GetDelayTimeEPKNS0_9DelayTypeE, 0) == 200000000);
    Ctx *c = call();
    c->x[0] = obj(0), c->x[1] = 1000000;   /* 1 ms: 48 samples */
    imp__ZN2nn5audio12SetDelayTimeEPNS0_9DelayTypeENS_8TimeSpanE(c);
    CHECK(ask(imp__ZN2nn5audio12GetDelayTimeEPKNS0_9DelayTypeE, 0) == 1000000);
    c = call();
    c->x[0] = obj(0), c->x[1] = 900000000;   /* (more than the maximum: held to it) */
    imp__ZN2nn5audio12SetDelayTimeEPNS0_9DelayTypeENS_8TimeSpanE(c);
    CHECK(ask(imp__ZN2nn5audio12GetDelayTimeEPKNS0_9DelayTypeE, 0) == 200000000);
    c = call();
    c->x[0] = obj(0), c->x[1] = 1000000;
    imp__ZN2nn5audio12SetDelayTimeEPNS0_9DelayTypeENS_8TimeSpanE(c);
    delay_float(imp__ZN2nn5audio14SetDelayInGainEPNS0_9DelayTypeEf, 0, 1.0f);
    delay_float(imp__ZN2nn5audio20SetDelayFeedbackGainEPNS0_9DelayTypeEf, 0, 0.5f);
    delay_float(imp__ZN2nn5audio15SetDelayDryGainEPNS0_9DelayTypeEf, 0, 0.0f);
    CHECK(ask(imp__ZN2nn5audio14IsDelayEnabledEPKNS0_9DelayTypeE, 0) == 0);
    enable(imp__ZN2nn5audio15SetDelayEnabledEPNS0_9DelayTypeEb, 0, 1);
    CHECK(ask(imp__ZN2nn5audio14IsDelayEnabledEPKNS0_9DelayTypeE, 0) == 1);
    memset(mixes[0].buf, 0, sizeof mixes[0].buf);
    mixes[0].buf[0][0] = 1.0f;
    effects_frame(0);
    for (int i = 0; i < FRAME; i++) {   /* (echo k at 48 k samples: (feedback x 0.98)^(k-1)) */
        float want = 0.0f;
        if (i > 0 && i % 48 == 0) want = powf(0.5f * 0.97998046875f, (float)(i / 48 - 1));
        CHECK(fabsf(mixes[0].buf[0][i] - want) < 1e-6f);
    }
    /* removed: the work buffer back, the slot free, the handle cleared */
    c = call();
    c->x[0] = CONFIG, c->x[1] = obj(0), c->x[2] = MIX0;
    REMOVE_DELAY(c);
    CHECK(c->x[0] == 0x1234 && !delays[0].used && G64(obj(0)) == 0);
    CHECK(ask(imp__ZN2nn5audio14IsDelayEnabledEPKNS0_9DelayTypeE, 0) == 0);
}

/* A mix runs its effects in the order they were added: a delay that copies buffer 0 to 1, a biquad halving buffer 1. */
static void order(void) {
    for (int first_delay = 0; first_delay < 2; first_delay++) {
        reset();
        const int8_t in[1] = {0}, out[1] = {1}, one[1] = {1};
        if (first_delay) add_delay_at(0, 10000000, 1), add_biquad_at(1);
        else add_biquad_at(1), add_delay_at(0, 10000000, 1);
        map(imp__ZN2nn5audio19SetDelayInputOutputEPNS0_9DelayTypeEPKaS4_i, 0, in, out, 1);
        map(imp__ZN2nn5audio26SetBiquadFilterInputOutputEPNS0_16BiquadFilterTypeEPKaS4_i, 1, one, one, 1);
        biquad_param(1, 1, 0.5f, 0.0f, 0.0f, 0.0f, 0.0f);
        enable(imp__ZN2nn5audio22SetBiquadFilterEnabledEPNS0_16BiquadFilterTypeEb, 1, 1);
        synthetic();
        float b0[FRAME];
        memcpy(b0, mixes[0].buf[0], sizeof b0);
        effects_frame(0);
        for (int i = 0; i < FRAME; i++) CHECK(mixes[0].buf[1][i] == (first_delay ? b0[i] * 0.5f : b0[i]));
    }
}

/* RemoveI3dl2Reverb frees the slot: 16 adds fill the table, one removed, the next add is taken. */
static void reverb_slots(void) {
    reset();
    for (int i = 0; i < MAX_EFFECTS + 1; i++) {
        Ctx *c = call();
        c->x[0] = CONFIG, c->x[1] = obj(i), c->x[2] = 0x2000 + (uint64_t)i, c->x[3] = 0x100, c->x[4] = MIX0, c->x[5] = 2;
        ADD_REVERB(c);
        CHECK(i < MAX_EFFECTS ? c->x[0] == 0 : c->x[0] != 0);
    }
    Ctx *c = call();
    c->x[0] = CONFIG, c->x[1] = obj(3), c->x[2] = MIX0;
    REMOVE_REVERB(c);
    CHECK(c->x[0] == 0x2003 && !reverbs[3].used && G64(obj(3)) == 0);
    c = call();
    c->x[0] = CONFIG, c->x[1] = obj(20), c->x[2] = 0x3000, c->x[3] = 0x100, c->x[4] = MIX0, c->x[5] = 2;
    ADD_REVERB(c);
    CHECK(c->x[0] == 0 && reverbs[3].used && reverbs[3].seq > reverbs[15].seq);
}

/* The splitter destination's biquad: queued until the update, then on what goes to that destination only. */
static void splitter_biquad(void) {
    reset();
    splitters[0].used = 1, splitters[0].dests = 2, splitters[0].channels = 1;
    put_handle(SPLIT, K_SPLITTER, 0);
    uint8_t p[24] = {0};
    p[0] = 1;
    const float v[5] = {0.25f, 0.0f, 0.0f, 0.0f, 0.0f};
    memcpy(p + 4, v, sizeof v);
    memcpy(GP(PARAM), p, sizeof p);
    Ctx *c = call();
    c->x[0] = SPLIT, c->x[1] = 1, c->x[2] = MIX0, c->x[3] = 0, c->x[4] = PARAM;
    imp__ZN2nn5audio32SetSplitterBiquadFilterParameterEPNS0_12SplitterTypeEiPNS0_10SubMixTypeEiRKNS0_22TBiquadFilterParameterIfEE(c);
    CHECK(!splitters[0].bq_on[1][0] && ncmds == 1);
    commit();
    CHECK(splitters[0].bq_on[1][0] && !splitters[0].bq_on[0][0] && splitters[0].bq_b[1][0][0] == 0.25f);
    Voice voice = {0};
    voice.channels = 1;
    static float out[MAX_CH][FRAME];
    for (int i = 0; i < FRAME; i++) out[0][i] = (float)i;
    float (*result)[FRAME];
    split_filter(&splitters[0], 0, &voice, out, &result);
    CHECK(result == out);   /* (destination 0: no filter, the voice's samples as they are) */
    split_filter(&splitters[0], 1, &voice, out, &result);
    CHECK(result != out);
    for (int i = 0; i < FRAME; i++) CHECK(result[0][i] == 0.25f * (float)i && out[0][i] == (float)i);
    /* the game's reset (all zero) turns it off */
    memset(GP(PARAM), 0, 24);
    c = call();
    c->x[0] = SPLIT, c->x[1] = 1, c->x[2] = MIX0, c->x[3] = 0, c->x[4] = PARAM;
    imp__ZN2nn5audio32SetSplitterBiquadFilterParameterEPNS0_12SplitterTypeEiPNS0_10SubMixTypeEiRKNS0_22TBiquadFilterParameterIfEE(c);
    commit();
    CHECK(!splitters[0].bq_on[1][0]);
}

/* A released mix leaves the game's object empty (the game asks whether it is acquired before acquiring it again), and
   stays in the mixer until the update applies the release. */
static void mix_release(void) {
    reset();
    release_mix(MIX0);
    CHECK(G64(MIX0) == 0 && mixes[0].used && mixes[0].released && mix_index(MIX0) < 0);
    commit();
    CHECK(!mixes[0].used);
}

/* What the game reads back as floats (s0), and the device event. */
static void device(void) {
    Ctx *c = call();
    imp__ZN2nn5audio26GetAudioDeviceOutputVolumeEPKNS0_15AudioDeviceNameE(c);
    CHECK(got_float(c) == 1.0f);
    c = call();
    set_float(c, 0.5f);
    imp__ZN2nn5audio26SetAudioDeviceOutputVolumeEPKNS0_15AudioDeviceNameEf(c);
    c = call();
    imp__ZN2nn5audio26GetAudioDeviceOutputVolumeEPKNS0_15AudioDeviceNameE(c);
    CHECK(got_float(c) == 0.5f);
    c = call();
    imp__ZN2nn5audio34GetAudioRendererVoiceDropParameterENS0_19AudioRendererHandleE(c);
    CHECK(got_float(c) == 1.0f);
    c = call();
    c->x[0] = 0x700;
    imp__ZN2nn5audio36AcquireAudioOutputDeviceNotificationEPNS_2os11SystemEventE(c);
    CHECK(event_key == 0x700);
}

int main(void) {
    bypass();
    delay_echo();
    order();
    reverb_slots();
    splitter_biquad();
    mix_release();
    device();
    reset();
    puts("audio effects: bypass, delay echo, effect order, reverb removal, splitter biquad, mix release, device answers: ok");
    return 0;
}
