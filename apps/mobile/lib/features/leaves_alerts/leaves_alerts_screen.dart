import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/config.dart';
import '../../core/providers.dart';

class LeavesAlertsScreen extends ConsumerStatefulWidget {
  const LeavesAlertsScreen({super.key});

  @override
  ConsumerState<LeavesAlertsScreen> createState() => _LeavesAlertsScreenState();
}

class _LeavesAlertsScreenState extends ConsumerState<LeavesAlertsScreen> {
  final _daysCtrl = TextEditingController(text: '2');
  final _datesCtrl = TextEditingController(text: 'Dec 22–23');
  String _leaveType = 'Casual';
  String _team = 'Core Engineering';
  bool _submitting = false;
  String? _leaveMsg;

  @override
  void dispose() {
    _daysCtrl.dispose();
    _datesCtrl.dispose();
    super.dispose();
  }

  Future<void> _submitLeave() async {
    final days = int.tryParse(_daysCtrl.text.trim()) ?? 1;
    setState(() => _submitting = true);
    try {
      final res = await ref.read(apiClientProvider).submitLeave(
            leaveType: _leaveType,
            days: days,
            dateLabel: _datesCtrl.text.trim(),
            projectTeam: _team,
          );
      await ref.read(leavesProvider.notifier).refresh();
      final warn = res['overlap_warning'] == true;
      setState(() {
        _leaveMsg = warn
            ? 'Submitted ${res['reference']}: WARNING — >30% concurrent team overlap flagged!'
            : 'Submitted ${res['reference']} (${res['status']}) cleanly.';
      });
    } catch (_) {
      await ref.read(syncQueueProvider.notifier).enqueue('LEAVE', {
        'leave_type': _leaveType,
        'days': days,
        'date_label': _datesCtrl.text.trim(),
        'project_team': _team,
      });
      setState(() => _leaveMsg = 'Offline: leave request saved to local SQLite queue.');
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final leavesAsync = ref.watch(leavesProvider);
    final alertsAsync = ref.watch(alertsProvider);

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'Apply for Leave',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _leaveType,
                        decoration: const InputDecoration(labelText: 'Leave Type'),
                        items: const ['Casual', 'Sick', 'Privilege', 'WFH']
                            .map((t) => DropdownMenuItem(value: t, child: Text(t)))
                            .toList(),
                        onChanged: (v) => setState(() => _leaveType = v ?? 'Casual'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextField(
                        controller: _daysCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(labelText: 'Days'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _datesCtrl,
                        decoration: const InputDecoration(labelText: 'Date Window'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _team,
                        decoration: const InputDecoration(labelText: 'Project Team'),
                        items: const ['Core Engineering', 'VisionGate AI', 'Delivery', 'Finance & Ops']
                            .map((t) => DropdownMenuItem(value: t, child: Text(t)))
                            .toList(),
                        onChanged: (v) => setState(() => _team = v ?? _team),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: _submitting ? null : _submitLeave,
                  style: FilledButton.styleFrom(backgroundColor: PeopleSyncTheme.indigo),
                  child: Text(_submitting ? 'Submitting...' : 'Submit Leave Request'),
                ),
                if (_leaveMsg != null) ...[
                  const SizedBox(height: 8),
                  Text(_leaveMsg!, style: const TextStyle(fontSize: 12.5, color: PeopleSyncTheme.muted)),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      'Push Compliance & SLA Alerts',
                      style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    ),
                    TextButton(
                      onPressed: () {
                        ref.read(pushAlertServiceProvider).showLocalPush(
                              title: 'Compliance SLA Reminder',
                              body: 'Verify GSTR-3B & SSL expiry deadlines in PeopleSync.',
                            );
                      },
                      child: const Text('Test Push'),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                alertsAsync.when(
                  loading: () => const Center(child: CircularProgressIndicator()),
                  error: (e, _) => Text('Offline alerts mode ($e)', style: const TextStyle(fontSize: 12)),
                  data: (alerts) {
                    if (alerts.isEmpty) {
                      return const Text('No active compliance or SLA alerts.');
                    }
                    return Column(
                      children: alerts
                          .map(
                            (a) => ListTile(
                              contentPadding: EdgeInsets.zero,
                              leading: Icon(
                                a.isRead ? Icons.notifications_none : Icons.notification_important,
                                color: a.isRead ? PeopleSyncTheme.muted : PeopleSyncTheme.amber,
                              ),
                              title: Text(a.title, style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600)),
                              subtitle: Text('${a.category} · Module ${a.moduleId}'),
                              trailing: a.isRead
                                  ? const Text('Read', style: TextStyle(fontSize: 11, color: PeopleSyncTheme.muted))
                                  : TextButton(
                                      onPressed: () => ref.read(alertsProvider.notifier).markRead(a.id),
                                      child: const Text('Ack'),
                                    ),
                            ),
                          )
                          .toList(),
                    );
                  },
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('My Recent Leaves', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
                const SizedBox(height: 8),
                leavesAsync.when(
                  loading: () => const Text('Loading leaves...'),
                  error: (_, _) => const Text('Showing cached leave requests when available.'),
                  data: (rows) {
                    if (rows.isEmpty) return const Text('No leave requests logged.');
                    return Column(
                      children: rows
                          .map(
                            (lv) => ListTile(
                              contentPadding: EdgeInsets.zero,
                              title: Text('${lv.reference} · ${lv.leaveType} (${lv.days}d)'),
                              subtitle: Text('${lv.dateLabel} · ${lv.projectTeam}'),
                              trailing: Chip(
                                label: Text(lv.overlapWarning ? 'Overlap!' : lv.status),
                              ),
                            ),
                          )
                          .toList(),
                    );
                  },
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
