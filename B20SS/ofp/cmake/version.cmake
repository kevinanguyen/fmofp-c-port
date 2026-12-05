# Writes fmofp/version.hpp: the project version, the git commit the build was made from and the ICD version, for
# every program's --version (punch list Q9). Run at every build (cmake -P), so the commit follows the working tree
# without a reconfigure; the header is rewritten only when its text changes, so an unchanged tree rebuilds nothing.
#
#   cmake -DOFP_SOURCE_DIR=<B20SS/ofp> -DOFP_VERSION=<x.y.z> -DOUT=<header> -P version.cmake

# The MSYS2 UCRT64 shell the Windows build runs in has no git on its PATH unless MSYS2's own is installed: look
# where Git for Windows installs as well.
find_program(OFP_GIT git
    PATHS "$ENV{ProgramW6432}/Git/cmd" "$ENV{ProgramFiles}/Git/cmd" "C:/Program Files/Git/cmd")
set(commit "unknown")
if(OFP_GIT)
    execute_process(
        COMMAND "${OFP_GIT}" -C "${OFP_SOURCE_DIR}" describe --always --dirty --abbrev=10
        OUTPUT_VARIABLE described
        RESULT_VARIABLE described_status
        OUTPUT_STRIP_TRAILING_WHITESPACE
        ERROR_QUIET)
    if(described_status EQUAL 0 AND NOT described STREQUAL "")
        set(commit "${described}")
    endif()
endif()

# No git to run (Git for Windows installs anywhere, and MSYS2's PATH does not see it): read HEAD from the
# repository's files. A worktree's .git is a file naming its git dir, whose `commondir` holds the shared refs.
# No -dirty mark this way: that needs git.
if(commit STREQUAL "unknown")
    get_filename_component(repo "${OFP_SOURCE_DIR}/../.." ABSOLUTE)
    set(git_dir "${repo}/.git")
    if(NOT IS_DIRECTORY "${git_dir}" AND EXISTS "${git_dir}")
        file(READ "${git_dir}" pointer)
        string(REGEX REPLACE "^gitdir: *([^\r\n]*).*$" "\\1" git_dir "${pointer}")
        if(NOT IS_ABSOLUTE "${git_dir}")
            set(git_dir "${repo}/${git_dir}")
        endif()
    endif()
    set(common_dir "${git_dir}")
    if(EXISTS "${git_dir}/commondir")
        file(READ "${git_dir}/commondir" common)
        string(STRIP "${common}" common)
        if(IS_ABSOLUTE "${common}")
            set(common_dir "${common}")
        else()
            set(common_dir "${git_dir}/${common}")
        endif()
    endif()
    if(EXISTS "${git_dir}/HEAD")
        file(READ "${git_dir}/HEAD" head)
        string(STRIP "${head}" head)
        set(hash "")
        if(head MATCHES "^ref: (.+)$")
            set(ref "${CMAKE_MATCH_1}")
            if(EXISTS "${common_dir}/${ref}")
                file(READ "${common_dir}/${ref}" hash)
            elseif(EXISTS "${common_dir}/packed-refs")
                file(STRINGS "${common_dir}/packed-refs" packed REGEX " ${ref}$")
                string(REGEX REPLACE " .*$" "" hash "${packed}")
            endif()
        else()
            set(hash "${head}")
        endif()
        string(STRIP "${hash}" hash)
        if(hash MATCHES "^[0-9a-f]+$")
            string(SUBSTRING "${hash}" 0 10 commit)
        endif()
    endif()
endif()

set(text "// GENERATED at build time by B20SS/ofp/cmake/version.cmake. Do not edit.
//
// What a program says to --version: the release (CMake's project version), the commit it was built from
// (git describe: a hash, with -dirty if the tree had uncommitted changes) and the ICD it speaks.

#ifndef FMOFP_VERSION_HPP
#define FMOFP_VERSION_HPP

#include <cstdio>
#include <cstring>

#include <fmofp/icd/version.hpp>

namespace fmofp {

constexpr const char* kOfpVersion = \"${OFP_VERSION}\";
constexpr const char* kGitCommit = \"${commit}\";

// True when the command line is exactly `--version`.
inline bool version_requested(int argc, char** argv) {
    return argc == 2 && argv[1] != nullptr && std::strcmp(argv[1], \"--version\") == 0;
}

// One line, the same shape for every program: name, release, commit, ICD version.
inline void print_version(const char* program) {
    std::printf(\"%s %s (commit %s, ICD %u.%u %s)\\n\", program, kOfpVersion, kGitCommit,
                static_cast<unsigned>(icd::kIcdMajor), static_cast<unsigned>(icd::kIcdMinor), icd::kIcdStatus);
}

}  // namespace fmofp

#endif
")

set(old "")
if(EXISTS "${OUT}")
    file(READ "${OUT}" old)
endif()
if(NOT old STREQUAL text)
    file(WRITE "${OUT}" "${text}")
endif()
