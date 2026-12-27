/* -*- c++ -*- */
/*
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

#ifndef INCLUDED_GR_BLOCKS_WAVFILE_SF_OPEN_H
#define INCLUDED_GR_BLOCKS_WAVFILE_SF_OPEN_H

#include <sndfile.h>
#include <string>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace gr {
namespace blocks {

/*
 * Open a sound file with a UTF-8 path.
 *
 * GNU Radio strings are UTF-8 on Windows, but libsndfile's sf_open() treats
 * its narrow path argument as the ANSI code page, so files under directories
 * with non-ASCII names (for example Chinese) fail to open.  Convert the path
 * to UTF-16 and use sf_wchar_open() instead.
 */
inline SNDFILE* wavfile_sf_open(const std::string& path, int mode, SF_INFO* info)
{
#ifdef _WIN32
    int n = MultiByteToWideChar(CP_UTF8, 0, path.c_str(), -1, nullptr, 0);
    if (n > 0) {
        std::wstring w(static_cast<size_t>(n), L'\0');
        if (MultiByteToWideChar(CP_UTF8, 0, path.c_str(), -1, &w[0], n) > 0) {
            return sf_wchar_open(w.c_str(), mode, info);
        }
    }
#endif
    return sf_open(path.c_str(), mode, info);
}

} // namespace blocks
} // namespace gr

#endif /* INCLUDED_GR_BLOCKS_WAVFILE_SF_OPEN_H */
