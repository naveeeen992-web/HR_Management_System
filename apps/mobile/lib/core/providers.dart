import 'dart:convert';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'api_client.dart';
import 'config.dart';
import 'local_db.dart';
import 'models.dart';
import 'push_service.dart';

final localDbProvider = Provider<LocalDb>((ref) => LocalDb());

final pushAlertServiceProvider = Provider<PushAlertService>((ref) {
  final svc = PushAlertService();
  ref.onDispose(svc.disconnect);
  return svc;
});

final apiClientProvider = Provider<MobileApiClient>((ref) {
  final auth = ref.watch(authProvider);
  return MobileApiClient(baseUrl: auth.baseUrl, token: auth.token);
});

class AuthState {
  const AuthState({
    this.user,
    this.token,
    required this.baseUrl,
    this.loading = true,
    this.error,
  });

  final AuthUser? user;
  final String? token;
  final String baseUrl;
  final bool loading;
  final String? error;

  bool get isAuthenticated => user != null && token != null && token!.isNotEmpty;

  AuthState copyWith({
    AuthUser? user,
    String? token,
    String? baseUrl,
    bool? loading,
    String? error,
    bool clearUser = false,
  }) {
    return AuthState(
      user: clearUser ? null : (user ?? this.user),
      token: clearUser ? null : (token ?? this.token),
      baseUrl: baseUrl ?? this.baseUrl,
      loading: loading ?? this.loading,
      error: error,
    );
  }
}

class AuthNotifier extends Notifier<AuthState> {
  @override
  AuthState build() {
    Future.microtask(_restore);
    return AuthState(baseUrl: AppConfig.defaultBaseUrl, loading: true);
  }

  LocalDb get _db => ref.read(localDbProvider);

  Future<void> _restore() async {
    try {
      final savedUrl = await _db.getKv('base_url');
      final savedToken = await _db.getKv('access_token');
      final savedUser = await _db.getKv('user_json');
      final url = (savedUrl != null && savedUrl.isNotEmpty) ? savedUrl : AppConfig.defaultBaseUrl;
      AuthUser? user;
      if (savedUser != null && savedUser.isNotEmpty) {
        user = AuthUser.fromJson(jsonDecode(savedUser) as Map<String, dynamic>);
      }
      state = AuthState(
        user: user,
        token: savedToken,
        baseUrl: url,
        loading: false,
      );
      if (user != null) {
        _connectWs(url);
        await ref.read(syncQueueProvider.notifier).load();
      }
    } catch (_) {
      state = state.copyWith(loading: false);
    }
  }

  void _connectWs(String url) {
    final client = MobileApiClient(baseUrl: url, token: state.token);
    ref.read(pushAlertServiceProvider).connectEvents(
      client.wsEventsUri(),
      onEvent: (_, _) {
        ref.read(alertsProvider.notifier).refresh();
        if (state.user?.canApproveInbox == true) {
          ref.read(approvalsProvider.notifier).refresh();
        }
      },
    );
  }

  Future<void> setBaseUrl(String nextUrl) async {
    final cleaned = nextUrl.trim().replaceAll(RegExp(r'/$'), '');
    await _db.setKv('base_url', cleaned);
    state = state.copyWith(baseUrl: cleaned);
  }

  Future<bool> signIn({
    required String email,
    required String password,
    String? totpCode,
    String? baseUrlOverride,
  }) async {
    final url = (baseUrlOverride != null && baseUrlOverride.trim().isNotEmpty)
        ? baseUrlOverride.trim().replaceAll(RegExp(r'/$'), '')
        : state.baseUrl;
    state = state.copyWith(loading: true, baseUrl: url, error: null);
    try {
      final api = MobileApiClient(baseUrl: url);
      final res = await api.login(email: email, password: password, totpCode: totpCode);
      await _db.setKv('base_url', url);
      await _db.setKv('access_token', res.accessToken);
      await _db.setKv('user_json', jsonEncode(res.user.toJson()));
      state = AuthState(
        user: res.user,
        token: res.accessToken,
        baseUrl: url,
        loading: false,
      );
      _connectWs(url);
      await ref.read(syncQueueProvider.notifier).load();
      return true;
    } catch (err) {
      state = state.copyWith(loading: false, error: err.toString());
      return false;
    }
  }

  Future<void> signOut() async {
    ref.read(pushAlertServiceProvider).disconnect();
    await _db.clearSession();
    state = AuthState(baseUrl: state.baseUrl, loading: false);
  }
}

final authProvider = NotifierProvider<AuthNotifier, AuthState>(AuthNotifier.new);

class SyncQueueNotifier extends Notifier<List<PendingSyncItem>> {
  @override
  List<PendingSyncItem> build() => const [];

  LocalDb get _db => ref.read(localDbProvider);

  Future<void> load() async {
    state = await _db.listPendingSync();
  }

  Future<void> enqueue(String actionType, Map<String, dynamic> payload) async {
    await _db.enqueueSync(actionType, payload);
    state = await _db.listPendingSync();
  }

  Future<({int synced, int failed})> flush() async {
    final api = ref.read(apiClientProvider);
    final items = await _db.listPendingSync();
    int synced = 0;
    int failed = 0;
    for (final item in items) {
      try {
        switch (item.actionType) {
          case 'CHECKIN':
            await api.mobileCheckin(
              checkinTime: (item.payload['checkin_time'] ?? '09:05').toString(),
              latitude: (item.payload['latitude'] as num).toDouble(),
              longitude: (item.payload['longitude'] as num).toDouble(),
              wifiBssid: item.payload['wifi_bssid'] as String?,
              biometricVerified: item.payload['biometric_verified'] != false,
              source: (item.payload['source'] ?? 'MOBILE_GEO').toString(),
              offlineRecordedAt: item.createdAt,
            );
          case 'APPROVAL':
            await api.decideApproval(
              item.payload['item_id'].toString(),
              item.payload['decision'].toString(),
            );
          case 'EXPENSE':
            var receiptKey = (item.payload['receipt_key'] ?? '').toString();
            final receiptB64 = item.payload['receipt_base64'] as String?;
            if (receiptKey.isEmpty && receiptB64 != null && receiptB64.isNotEmpty) {
              receiptKey = await api.uploadExpenseReceipt(
                filename: (item.payload['receipt_filename'] ?? 'receipt.jpg').toString(),
                contentBase64: receiptB64,
              );
            }
            await api.submitExpense(
              category: item.payload['category'].toString(),
              costCenter: item.payload['cost_center'].toString(),
              amount: (item.payload['amount'] as num).toDouble(),
              expenseType: (item.payload['expense_type'] ?? 'CLAIM').toString(),
              vendorGstin: (item.payload['vendor_gstin'] ?? '').toString(),
              inputGstAmount: (item.payload['input_gst_amount'] as num?)?.toDouble() ?? 0.0,
              receiptKey: receiptKey,
            );
          case 'LEAVE':
            await api.submitLeave(
              leaveType: item.payload['leave_type'].toString(),
              days: (item.payload['days'] as num).toInt(),
              dateLabel: item.payload['date_label'].toString(),
              projectTeam: (item.payload['project_team'] ?? 'Core Engineering').toString(),
            );
        }
        await _db.removePendingSync(item.id);
        synced++;
      } catch (err) {
        await _db.markPendingSyncError(item.id, err.toString());
        failed++;
      }
    }
    state = await _db.listPendingSync();
    return (synced: synced, failed: failed);
  }
}

final syncQueueProvider = NotifierProvider<SyncQueueNotifier, List<PendingSyncItem>>(
  SyncQueueNotifier.new,
);

class ApprovalsNotifier extends Notifier<AsyncValue<List<ApprovalItem>>> {
  @override
  AsyncValue<List<ApprovalItem>> build() {
    Future.microtask(refresh);
    return const AsyncValue.loading();
  }

  Future<void> refresh() async {
    final auth = ref.read(authProvider);
    if (!auth.isAuthenticated) return;
    final db = ref.read(localDbProvider);
    try {
      final items = await ref.read(apiClientProvider).fetchApprovals();
      await db.cacheApprovals(items);
      state = AsyncValue.data(items);
    } catch (err, st) {
      final cached = await db.loadCachedApprovals();
      if (cached.isNotEmpty) {
        state = AsyncValue.data(cached);
      } else {
        state = AsyncValue.error(err, st);
      }
    }
  }

  Future<bool> decide(String itemId, String decision) async {
    try {
      await ref.read(apiClientProvider).decideApproval(itemId, decision);
      final remaining = (state.valueOrNull ?? []).where((a) => a.id != itemId).toList();
      await ref.read(localDbProvider).cacheApprovals(remaining);
      state = AsyncValue.data(remaining);
      return true;
    } catch (_) {
      await ref.read(syncQueueProvider.notifier).enqueue('APPROVAL', {
        'item_id': itemId,
        'decision': decision,
      });
      final remaining = (state.valueOrNull ?? []).where((a) => a.id != itemId).toList();
      state = AsyncValue.data(remaining);
      return false;
    }
  }
}

final approvalsProvider = NotifierProvider<ApprovalsNotifier, AsyncValue<List<ApprovalItem>>>(
  ApprovalsNotifier.new,
);

class LeavesNotifier extends Notifier<AsyncValue<List<LeaveRequestItem>>> {
  @override
  AsyncValue<List<LeaveRequestItem>> build() {
    Future.microtask(refresh);
    return const AsyncValue.loading();
  }

  Future<void> refresh() async {
    final auth = ref.read(authProvider);
    if (!auth.isAuthenticated) return;
    final db = ref.read(localDbProvider);
    try {
      final rows = await ref.read(apiClientProvider).fetchLeaves();
      await db.cacheLeaves(rows);
      state = AsyncValue.data(rows);
    } catch (err, st) {
      final cached = await db.loadCachedLeaves();
      if (cached.isNotEmpty) {
        state = AsyncValue.data(cached);
      } else {
        state = AsyncValue.error(err, st);
      }
    }
  }
}

final leavesProvider = NotifierProvider<LeavesNotifier, AsyncValue<List<LeaveRequestItem>>>(
  LeavesNotifier.new,
);

class AlertsNotifier extends Notifier<AsyncValue<List<ComplianceAlertItem>>> {
  @override
  AsyncValue<List<ComplianceAlertItem>> build() {
    Future.microtask(refresh);
    return const AsyncValue.loading();
  }

  Future<void> refresh() async {
    final auth = ref.read(authProvider);
    if (!auth.isAuthenticated) return;
    final db = ref.read(localDbProvider);
    try {
      final rows = await ref.read(apiClientProvider).fetchAlerts();
      await db.cacheAlerts(rows);
      state = AsyncValue.data(rows);
    } catch (err, st) {
      final cached = await db.loadCachedAlerts();
      if (cached.isNotEmpty) {
        state = AsyncValue.data(cached);
      } else {
        state = AsyncValue.error(err, st);
      }
    }
  }

  Future<void> markRead(String alertId) async {
    try {
      await ref.read(apiClientProvider).markAlertRead(alertId);
      final updated = (state.valueOrNull ?? [])
          .map((a) => a.id == alertId ? a.copyWith(isRead: true) : a)
          .toList();
      await ref.read(localDbProvider).cacheAlerts(updated);
      state = AsyncValue.data(updated);
    } catch (_) {}
  }
}

final alertsProvider = NotifierProvider<AlertsNotifier, AsyncValue<List<ComplianceAlertItem>>>(
  AlertsNotifier.new,
);
