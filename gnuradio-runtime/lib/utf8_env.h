/* -*- c++ -*- */
/*
 * Copyright 2024 Free Software Foundation, Inc.
 *
 * This file is part of GNU Radio
 *
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 */

#ifndef INCLUDED_GR_UTF8_ENV_H
#define INCLUDED_GR_UTF8_ENV_H

#include <filesystem>
#include <string>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <cstdlib>
#else
#include <cstdlib>
#endif

namespace gr {
namespace detail {

/*
 * Read an environment variable and always return its value as UTF-8.
 *
 * On Windows, the narrow CRT getenv() returns the ANSI code page (e.g. GBK on
 * a Chinese system), which is not valid UTF-8; feeding those bytes into
 * std::filesystem::path (libstdc++ assumes UTF-8 for narrow strings on
 * Windows) throws "Cannot convert character sequence", and even if a path
 * object were produced, narrow fopen()/ifstream(char*) cannot open non-ASCII
 * names.  So on Windows we read the wide environment block with _wgetenv()
 * and convert the result to UTF-8; on other platforms getenv() is already
 * UTF-8 (or whatever the locale uses, which is also what paths expect).
 */
inline std::string env_utf8(const char* name)
{
#ifdef _WIN32
    if (!name || !*name)
        return {};
    wchar_t wname[128];
    int n = MultiByteToWideChar(CP_UTF8, 0, name, -1, wname, 128);
    if (n <= 0)
        return {};
    const wchar_t* value = _wgetenv(wname);
    if (!value)
        return {};
    int len = WideCharToMultiByte(CP_UTF8, 0, value, -1, nullptr, 0, nullptr, nullptr);
    if (len <= 1)
        return {};
    std::string out(static_cast<size_t>(len - 1), '\0');
    WideCharToMultiByte(CP_UTF8, 0, value, -1, &out[0], len, nullptr, nullptr);
    return out;
#else
    if (!name || !*name)
        return {};
    const char* value = std::getenv(name);
    return value ? std::string(value) : std::string();
#endif
}

} // namespace detail
} // namespace gr

#endif /* INCLUDED_GR_UTF8_ENV_H */
