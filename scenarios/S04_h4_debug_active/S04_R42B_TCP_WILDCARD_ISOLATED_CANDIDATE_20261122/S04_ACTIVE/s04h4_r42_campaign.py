#!/usr/bin/env python3
"""S04 MARTe Debug ACTIVE — R4.2-B controlled TCP policy, serial 3/10/N campaigns.

Academic B candidate, not an installed Benchmark+ menu. Supports every original
S03-H4 R4.2 guided per-signal feature; native runs require explicit TTY consent.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

import s04h4_engine_v2 as idle
from s04h4_active_campaign import Campaign, Stop
from s04h4_active_engine_v2 import run_campaign
from s04h4_r42_campaign_owner import R42CampaignOwner
from s04h4_r42_single_verdict_check import validator_r42


def verify_environment(owner):
    """Read-only component authentication and preflight; never start MARTe2."""
    suite = idle.physical_directory(str(owner.suite))
    root = idle.registration(suite)
    validator_r42()
    layout = owner.h4.i12_runtime_layout_for_args(
        argparse.Namespace(suite_root=suite, runtime_profile='r52'))
    clear = owner.h4.i12_tcp_and_udp_ports_clear()
    if not clear:
        raise Stop('NATIVE_R42_PORTS_NOT_CLEAR')
    return {'suite_root': str(suite), 'runs_root': str(root),
            'runtime_profile': 'r52', 'references': layout['references'],
            'ports_clear': clear, 'r42b_candidate_authenticated': True,
            'native_qualification': 'PENDING_CAMPAIGN_EVIDENCE',
            'real_time_performance': 'OUT_OF_SCOPE_NOT_VALIDATED'}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite-root', required=True, type=Path,
                   help='Existing authenticated Benchmark+ installation')
    p.add_argument('--purpose', choices=('DEVELOPMENT','ACCEPTANCE','AD_HOC_TEST'),
                   default=None, help='3, 10 or N serial sessions')
    p.add_argument('--runs', type=int, help='1 to 100, AD_HOC_TEST only')
    p.add_argument('--advanced-sources', action='store_true',
                   help='Preserve the original R4.2 FileWriter observation selection')
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument('--preflight', action='store_true',
                        help='Read-only authentication; no MARTe2 and no writes')
    action.add_argument('--native-campaign', action='store_true',
                        help='Execute ONLY after a reviewed TTY campaign consent')
    args = p.parse_args(argv)
    try:
        if args.purpose is not None:
            campaign = Campaign.select(args.purpose, args.runs)
        elif args.runs is not None:
            raise Stop('RUN_COUNT_REQUIRES_AD_HOC_TEST_PURPOSE')
        else:
            campaign = None
        if args.native_campaign and not sys.stdin.isatty():
            raise Stop('NATIVE_CAMPAIGN_INTERACTIVE_TTY_REQUIRED')
        # In preflight mode no campaign choice is required.
        owner = R42CampaignOwner(args.suite_root,
                                 campaign.purpose if campaign else 'AD_HOC_TEST',
                                 campaign.runs if campaign else 1,
                                 runtime_profile='r52',
                                 advanced_sources=args.advanced_sources)
        preflight = verify_environment(owner)
        print('S04_PREFLIGHT=' + json.dumps(preflight, sort_keys=True), flush=True)
        if args.preflight:
            return 0
        if campaign is None:
            raise Stop('CAMPAIGN_PURPOSE_REQUIRED')
        print('S04 MARTe Debug ACTIVE — ' + campaign.purpose +
              '; runs=' + str(campaign.runs), flush=True)
        print('All original R4.2 guided choices (R4.2-B TCP policy) collected once.', flush=True)
        print('One native session at a time; no retries. FORCE only on eligible DDB1 scalars.', flush=True)
        print('No REAL/CODAC/Golden. RT performance is NOT qualified.', flush=True)
        print('A failed run or unverified restoration stops the campaign.', flush=True)
        outcome = run_campaign(campaign, owner, Path(preflight['suite_root']),
                               Path(preflight['runs_root']), native_campaign=True)
        print('S04_CAMPAIGN_STATUS=' + str(outcome['status']), flush=True)
        print('RUNS_VALIDATED=' + str(outcome['runs_validated']) + '/' + str(campaign.runs), flush=True)
        print('CAMPAIGN_DIR=' + str(outcome['campaign_dir']), flush=True)
        print('S04_STOP_REASON=' + str(outcome['reason']), flush=True)
        print('S04_AGGREGATE_STATUS=' + str(outcome['aggregate_validation'].get('status')), flush=True)
        print('RT_QUALIFICATION=OUT_OF_SCOPE_NOT_VALIDATED', flush=True)
        return 0 if outcome['status'] == 'COMPLETED' and outcome['aggregate_validation'].get('status') == 'S04_ACTIVE_CAMPAIGN_PASS' else 1
    except (Stop, idle.Stop, OSError, ValueError, RuntimeError, TypeError, KeyboardInterrupt) as exc:
        print('S04_REFUSED=' + str(exc), file=sys.stderr, flush=True)
        return 2


if __name__ == '__main__':
    sys.exit(main())
