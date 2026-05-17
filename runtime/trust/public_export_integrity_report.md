# Public Export Integrity Report

Generated: 2026-05-17T15:55:43Z  
Status: **PASS**

## Repo State
- Private HEAD: `777907bb410d6c53dc37d7c97bdf3b3252f4b78f`
- Public HEAD: `dc9c801a9a51602f53d78a248f48ca58e0c0c175`
- Public remote: `https://github.com/0xMpco/anvianta-keeta-agent-arena-public.git`

## Bundle Counts
- Local: {'commitments': 408, 'reveals': 408, 'audits': 408, 'public_keys': 10}
- Public: {'commitments': 408, 'reveals': 408, 'audits': 408, 'public_keys': 10}
- Match: YES

## Required Public Files
All required files present.

## Hash Parity
All hash parity checks passed.

## Failures
None.

## Warnings
None.

## Limitations
- Hash parity checks compare file content byte-for-byte; minor formatting differences will cause FAIL.
- Git status check reflects working-tree dirty files, not untracked files.
- Stale export manifest is detected by bundle hash absence from manifest text.
- Public repo remote URL match uses substring pattern, not exact URL.
