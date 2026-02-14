#!/bin/bash
# Push nova-memory to GitHub
# Run this script from your project root directory

set -e  # Exit on error

echo "🚀 Pushing Nova Memory to GitHub..."
echo ""

# Clean up any lock files
echo "1. Cleaning up lock files..."
rm -f .git/index.lock
rm -f .git/objects/*/tmp_obj_*

# Verify git config
echo "2. Verifying git config..."
git config user.name "Chetan Patil"
git config user.email "chetan12patil@gmail.com"
echo "   ✓ Name: $(git config user.name)"
echo "   ✓ Email: $(git config user.email)"
echo ""

# Stage all files
echo "3. Staging files..."
git add -A
echo "   ✓ Files staged"
echo ""

# Show what will be committed
echo "4. Files to be committed:"
git status --short | head -20
echo ""

# Create commit
echo "5. Creating commit..."
git commit -m "Initial release: Nova Memory - CI/CD for AI memory systems

Regression testing and audit trails for stateful AI applications.

Features:
- Deterministic receipts for every memory operation
- Regression court catches memory drift before production
- Explainable failures with structured diagnostics (rule/tag/metric/delta)
- Archive-only maintenance operations (rebalance, haircut, compress)
- Hash-verifiable state transitions for audit compliance

Components:
- Memory engine (livnium/) with merge/branch/counter decision tree
- HTTP API (server/) with /memory/write, /court, /eval, /maintenance
- Regression testing harness (eval/) with gold query sets
- Drift benchmark (benchmark/) demonstrating stability through operations
- Comprehensive test suite (tests/) proving determinism

Status:
✓ All tests pass (determinism, retrieval, maintenance)
✓ Benchmark shows PASS through 6 operations → FAIL on noise injection
✓ Court produces demo-grade structured failures
✓ Documentation complete with implementation guides

Next Steps:
- Grow gold set from 3 to 50-100 queries
- Add naive baseline comparison (BM25/cosine)
- Customer validation interviews
- Performance benchmarks at scale

License: Personal and educational use only (see LICENSE)

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"

echo "   ✓ Commit created"
echo ""

# Rename branch to main
echo "6. Setting branch to main..."
git branch -M main
echo "   ✓ Branch is main"
echo ""

# Add remote (will fail if already exists, that's okay)
echo "7. Adding GitHub remote..."
git remote add origin https://github.com/chetanxpatil/nova-memory.git 2>/dev/null || echo "   ℹ Remote already exists"
echo ""

# Push to GitHub
echo "8. Pushing to GitHub..."
echo "   (You may need to authenticate)"
git push -u origin main

echo ""
echo "✅ Successfully pushed to GitHub!"
echo ""
echo "📍 Your repository: https://github.com/chetanxpatil/nova-memory"
echo ""
echo "Next steps:"
echo "1. Go to https://github.com/chetanxpatil/nova-memory"
echo "2. Add topics: ai, regression-testing, vector-database, quality-assurance, memory-systems"
echo "3. Verify README looks good"
echo "4. Set repository to Private (Settings → Danger Zone) if needed"
echo ""
