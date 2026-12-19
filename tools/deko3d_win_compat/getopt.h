// vigilante8-nx (2026-12-19): a small getopt_long for uam's main.cpp when the PC tool is built with clang for the
// MSVC ABI (tools/deko3d_build_tools_win.bat), which has no <getopt.h>. Handles what uam uses: short options with
// arguments ("o:"), "--name value", "--name=value", and stops at the first non-option.
#pragma once
#include <stdio.h>
#include <string.h>

#define no_argument 0
#define required_argument 1
#define optional_argument 2

struct option { const char *name; int has_arg; int *flag; int val; };

static char *optarg = NULL;
static int optind = 1;

static inline int getopt_long(int argc, char *const argv[], const char *shortopts, const struct option *longopts,
                              int *longindex)
{
	optarg = NULL;
	if (optind >= argc) return -1;
	const char *a = argv[optind];
	if (a[0] != '-' || a[1] == '\0') return -1;
	if (a[1] == '-') {
		if (a[2] == '\0') { optind++; return -1; }
		const char *name = a + 2;
		const char *eq = strchr(name, '=');
		size_t len = eq ? (size_t)(eq - name) : strlen(name);
		for (int i = 0; longopts && longopts[i].name; i++) {
			if (strlen(longopts[i].name) != len || strncmp(longopts[i].name, name, len) != 0) continue;
			if (longindex) *longindex = i;
			optind++;
			if (longopts[i].has_arg != no_argument) {
				if (eq) optarg = (char *)eq + 1;
				else if (longopts[i].has_arg == required_argument) {
					if (optind >= argc) return '?';
					optarg = argv[optind++];
				}
			}
			if (longopts[i].flag) { *longopts[i].flag = longopts[i].val; return 0; }
			return longopts[i].val;
		}
		optind++;
		return '?';
	}
	char c = a[1];
	const char *p = strchr(shortopts, c);
	optind++;
	if (!p) return '?';
	if (p[1] == ':') {
		if (a[2] != '\0') optarg = (char *)a + 2;
		else if (optind < argc) optarg = argv[optind++];
		else return '?';
	}
	return c;
}
