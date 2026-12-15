import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/config.dart';
import 'core/providers.dart';
import 'features/approvals/approvals_screen.dart';
import 'features/auth/login_screen.dart';
import 'features/checkin/checkin_screen.dart';
import 'features/expenses/expense_screen.dart';
import 'features/leaves_alerts/leaves_alerts_screen.dart';

class PeopleSyncMobileApp extends ConsumerWidget {
  const PeopleSyncMobileApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);

    return MaterialApp(
      title: AppConfig.appName,
      debugShowCheckedModeBanner: false,
      theme: PeopleSyncTheme.light(),
      home: auth.loading
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : auth.isAuthenticated
              ? const _CompanionHome()
              : const LoginScreen(),
    );
  }
}

class _CompanionHome extends ConsumerStatefulWidget {
  const _CompanionHome();

  @override
  ConsumerState<_CompanionHome> createState() => _CompanionHomeState();
}

class _CompanionHomeState extends ConsumerState<_CompanionHome> {
  int _tabIdx = 0;

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    final pendingCount = ref.watch(syncQueueProvider).length;
    final canApprove = user?.canApproveInbox == true;

    final tabs = <({String label, IconData icon, Widget page})>[
      (label: 'Check-In', icon: Icons.fingerprint, page: const CheckinScreen()),
      if (canApprove)
        (label: 'Approvals', icon: Icons.verified_outlined, page: const ApprovalsScreen()),
      (label: 'Expenses', icon: Icons.receipt_long_outlined, page: const ExpenseScreen()),
      (label: 'Leave & Alerts', icon: Icons.notifications_active_outlined, page: const LeavesAlertsScreen()),
    ];

    final safeIdx = _tabIdx < tabs.length ? _tabIdx : 0;

    return Scaffold(
      appBar: AppBar(
        title: Text('${AppConfig.appName} · ${tabs[safeIdx].label}'),
        actions: [
          if (pendingCount > 0)
            Padding(
              padding: const EdgeInsets.only(right: 6),
              child: ActionChip(
                label: Text('$pendingCount queued'),
                onPressed: () => ref.read(syncQueueProvider.notifier).flush(),
              ),
            ),
          IconButton(
            tooltip: 'Sign out',
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(authProvider.notifier).signOut(),
          ),
        ],
      ),
      body: tabs[safeIdx].page,
      bottomNavigationBar: NavigationBar(
        selectedIndex: safeIdx,
        onDestinationSelected: (idx) => setState(() => _tabIdx = idx),
        destinations: tabs
            .map((t) => NavigationDestination(icon: Icon(t.icon), label: t.label))
            .toList(),
      ),
    );
  }
}
