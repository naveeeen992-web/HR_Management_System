import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/config.dart';
import '../../core/providers.dart';

class ApprovalsScreen extends ConsumerStatefulWidget {
  const ApprovalsScreen({super.key});

  @override
  ConsumerState<ApprovalsScreen> createState() => _ApprovalsScreenState();
}

class _ApprovalsScreenState extends ConsumerState<ApprovalsScreen> {
  String _filter = 'All';

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    if (user == null || !user.canApproveInbox) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            '1-Tap Approvals Inbox is restricted to Founder / Admin / Operations / Finance roles.',
            textAlign: TextAlign.center,
          ),
        ),
      );
    }

    final approvalsAsync = ref.watch(approvalsProvider);
    return RefreshIndicator(
      onRefresh: () => ref.read(approvalsProvider.notifier).refresh(),
      child: approvalsAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, _) => ListView(
          padding: const EdgeInsets.all(24),
          children: [
            Text('Unable to load approvals: $err'),
            const SizedBox(height: 12),
            ElevatedButton(
              onPressed: () => ref.read(approvalsProvider.notifier).refresh(),
              child: const Text('Retry'),
            ),
          ],
        ),
        data: (items) {
          final filtered = _filter == 'All'
              ? items
              : items.where((i) => i.entityType == _filter || i.kind.contains(_filter)).toList();

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    '1-Tap Approvals (${filtered.length})',
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                  IconButton(
                    icon: const Icon(Icons.refresh),
                    onPressed: () => ref.read(approvalsProvider.notifier).refresh(),
                  ),
                ],
              ),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: ['All', 'Expense', 'LeaveRequest', 'Quotation', 'PayrollRun']
                      .map(
                        (f) => Padding(
                          padding: const EdgeInsets.only(right: 6),
                          child: ChoiceChip(
                            label: Text(f),
                            selected: _filter == f,
                            onSelected: (_) => setState(() => _filter = f),
                          ),
                        ),
                      )
                      .toList(),
                ),
              ),
              const SizedBox(height: 12),
              if (filtered.isEmpty)
                const Card(
                  child: Padding(
                    padding: EdgeInsets.all(20),
                    child: Text('Inbox zero — all pending items have been decided.'),
                  ),
                ),
              for (final item in filtered) ...[
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(
                              child: Text(
                                '${item.reference} · ${item.kind}',
                                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                              ),
                            ),
                            Text(
                              item.amount,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                                color: PeopleSyncTheme.indigo,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Submitted by ${item.from} · Status: ${item.status}',
                          style: const TextStyle(color: PeopleSyncTheme.muted, fontSize: 12.5),
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: OutlinedButton(
                                onPressed: () => _handleDecision(item.id, 'Rejected'),
                                style: OutlinedButton.styleFrom(foregroundColor: PeopleSyncTheme.danger),
                                child: const Text('Reject'),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: FilledButton(
                                onPressed: () => _handleDecision(item.id, 'Approved'),
                                style: FilledButton.styleFrom(backgroundColor: PeopleSyncTheme.teal),
                                child: const Text('1-Tap Approve'),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 10),
              ],
            ],
          );
        },
      ),
    );
  }

  Future<void> _handleDecision(String id, String decision) async {
    final syncedNow = await ref.read(approvalsProvider.notifier).decide(id, decision);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          syncedNow
              ? '$decision stamped in audit log'
              : 'Offline: $decision queued in SQLite for sync',
        ),
      ),
    );
  }
}
