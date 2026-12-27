/* -*- c++ -*- */
/*
 * Copyright 2008,2013 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#ifdef HAVE_CONFIG_H
#include <config.h>
#endif

#include "scheduler_tpb.h"
#include "tpb_thread_body.h"
#include <gnuradio/prefs.h>
#include <gnuradio/thread/thread_body_wrapper.h>
#include <sstream>

#if defined(_WIN32) || defined(__WIN32__) || defined(WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <mutex>
#include <string>

namespace {
/*
 * Windows stability guard for running flowgraphs.
 *
 * Windows desktop builds of GNU Radio have historically suffered from USB
 * overflows and choppy audio/GUI because of:
 *  - the default 15.6 ms timer resolution (boost::condition_variable timed
 *    waits and sleeps wake up late),
 *  - EcoQoS / power throttling demoting background processes' scheduling,
 *  - NORMAL process priority being preempted by browsers/updaters.
 *
 * While at least one flowgraph is running we raise the timer resolution,
 * opt the process out of power throttling and (configurably) run the process
 * above normal priority. Everything is reference counted so nested/locked
 * flowgraphs and restarts behave, and restored on stop. All of it can be
 * disabled by setting [Windows] stability = false in config.conf.
 */
struct win_stability_state {
    std::mutex mutex;
    int refcount = 0;
    DWORD prev_priority_class = 0;
    UINT timer_period_ms = 0;
};

win_stability_state& win_stability()
{
    static win_stability_state state;
    return state;
}

HMODULE winmm_module()
{
    static HMODULE mod = LoadLibraryW(L"winmm.dll");
    return mod;
}

void win_stability_acquire()
{
    gr::prefs* p = gr::prefs::singleton();
    if (!p->get_bool("Windows", "stability", true))
        return;

    auto& st = win_stability();
    std::lock_guard<std::mutex> lock(st.mutex);
    if (st.refcount++ > 0)
        return;

    // Request a 1 ms timer resolution (configurable 1..15 ms).
    const long timer_ms = p->get_long("Windows", "timer_resolution_ms", 1);
    if (timer_ms > 0 && timer_ms <= 15) {
        if (HMODULE winmm = winmm_module()) {
            typedef UINT(WINAPI * time_begin_period_fn)(UINT);
            auto fn = reinterpret_cast<time_begin_period_fn>(
                reinterpret_cast<void*>(GetProcAddress(winmm, "timeBeginPeriod")));
            if (fn && fn(static_cast<UINT>(timer_ms)) == 0) {
                st.timer_period_ms = static_cast<UINT>(timer_ms);
            }
        }
    }

    // Opt out of EcoQoS / power throttling (Windows 8.1+).
    PROCESS_POWER_THROTTLING_STATE throttling = {};
    throttling.Version = PROCESS_POWER_THROTTLING_CURRENT_VERSION;
    throttling.ControlMask = PROCESS_POWER_THROTTLING_EXECUTION_SPEED;
    throttling.StateMask = 0;
    SetProcessInformation(GetCurrentProcess(),
                          ProcessPowerThrottling,
                          &throttling,
                          sizeof(throttling));

    // Raise the process priority class: above_normal (default), high, normal.
    const std::string proc_pri =
        p->get_string("Windows", "process_priority", "above_normal");
    DWORD target = 0;
    if (proc_pri == "above_normal")
        target = ABOVE_NORMAL_PRIORITY_CLASS;
    else if (proc_pri == "high")
        target = HIGH_PRIORITY_CLASS;
    else if (proc_pri == "normal")
        target = NORMAL_PRIORITY_CLASS;

    DWORD prev = GetPriorityClass(GetCurrentProcess());
    if (target != 0 && prev != 0 && prev != REALTIME_PRIORITY_CLASS && prev != target) {
        if (SetPriorityClass(GetCurrentProcess(), target)) {
            st.prev_priority_class = prev;
        }
    }
}

void win_stability_release()
{
    auto& st = win_stability();
    std::lock_guard<std::mutex> lock(st.mutex);
    if (st.refcount <= 0)
        return;
    if (--st.refcount > 0)
        return;

    if (st.prev_priority_class != 0) {
        SetPriorityClass(GetCurrentProcess(), st.prev_priority_class);
        st.prev_priority_class = 0;
    }
    if (st.timer_period_ms != 0) {
        if (HMODULE winmm = winmm_module()) {
            typedef UINT(WINAPI * time_end_period_fn)(UINT);
            auto fn = reinterpret_cast<time_end_period_fn>(
                reinterpret_cast<void*>(GetProcAddress(winmm, "timeEndPeriod")));
            if (fn)
                fn(st.timer_period_ms);
        }
        st.timer_period_ms = 0;
    }
}
} // namespace
#endif

namespace gr {

class tpb_container
{
    block_sptr d_block;
    int d_max_noutput_items;
    thread::barrier_sptr d_start_sync;

public:
    tpb_container(block_sptr block,
                  int max_noutput_items,
                  thread::barrier_sptr start_sync)
        : d_block(block), d_max_noutput_items(max_noutput_items), d_start_sync(start_sync)
    {
    }

    void operator()()
    {
        tpb_thread_body body(d_block, d_start_sync, d_max_noutput_items);
    }
};

scheduler_sptr
scheduler_tpb::make(flat_flowgraph_sptr ffg, int max_noutput_items, bool catch_exceptions)
{
    return scheduler_sptr(new scheduler_tpb(ffg, max_noutput_items, catch_exceptions));
}

scheduler_tpb::scheduler_tpb(flat_flowgraph_sptr ffg,
                             int max_noutput_items,
                             bool catch_exceptions)
    : scheduler(ffg, max_noutput_items, catch_exceptions)
{
    int block_max_noutput_items;

    // Get a topologically sorted vector of all the blocks in use.
    // Being topologically sorted probably isn't going to matter, but
    // there's a non-zero chance it might help...

    basic_block_vector_t used_blocks = ffg->calc_used_blocks();
    used_blocks = ffg->topological_sort(used_blocks);
    block_vector_t blocks = flat_flowgraph::make_block_vector(used_blocks);

    // Ensure that the done flag is clear on all blocks

    for (size_t i = 0; i < blocks.size(); i++) {
        blocks[i]->detail()->set_done(false);
    }

    thread::barrier_sptr start_sync =
        std::make_shared<thread::barrier>(blocks.size() + 1);

    // Fire off a thead for each block

#if defined(_WIN32) || defined(__WIN32__) || defined(WIN32)
    // Must happen before the worker threads are spawned so they inherit the
    // timer resolution / throttling state.
    win_stability_acquire();
    d_win_stability_held = true;
#endif

    try {
        for (size_t i = 0; i < blocks.size(); i++) {
            std::stringstream name;
            name << "thread-per-block[" << i << "]: " << blocks[i];

            // If set, use internal value instead of global value
            if (blocks[i]->is_set_max_noutput_items()) {
                block_max_noutput_items = blocks[i]->max_noutput_items();
            } else {
                block_max_noutput_items = max_noutput_items;
            }
            d_threads.create_thread(thread::thread_body_wrapper<tpb_container>(
                tpb_container(blocks[i], block_max_noutput_items, start_sync),
                name.str(),
                catch_exceptions));
        }
        start_sync->wait();
    } catch (...) {
#if defined(_WIN32) || defined(__WIN32__) || defined(WIN32)
        // The destructor will not run for a partially constructed object.
        if (d_win_stability_held) {
            win_stability_release();
            d_win_stability_held = false;
        }
#endif
        throw;
    }
}

scheduler_tpb::~scheduler_tpb()
{
    stop();
#if defined(_WIN32) || defined(__WIN32__) || defined(WIN32)
    if (d_win_stability_held) {
        win_stability_release();
        d_win_stability_held = false;
    }
#endif
}

void scheduler_tpb::stop() { d_threads.interrupt_all(); }

void scheduler_tpb::wait()
{
    d_threads.join_all();
#if defined(_WIN32) || defined(__WIN32__) || defined(WIN32)
    // The graph has finished: restore the process priority class and timer
    // resolution even if the top_block object stays alive (e.g. a GUI app or
    // a long-lived Python interpreter that starts/stops flowgraphs).
    if (d_win_stability_held) {
        win_stability_release();
        d_win_stability_held = false;
    }
#endif
}

} /* namespace gr */
