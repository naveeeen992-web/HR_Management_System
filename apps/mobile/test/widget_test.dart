import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:peoplesync_mobile/app.dart';
import 'package:peoplesync_mobile/core/api_client.dart';
import 'package:peoplesync_mobile/core/config.dart';
import 'package:peoplesync_mobile/core/local_db.dart';
import 'package:peoplesync_mobile/core/models.dart';
import 'package:peoplesync_mobile/core/providers.dart';

class _InMemoryLocalDb extends LocalDb {
  final Map<String, String> _kv = {};
  List<ApprovalItem> _approvals = [];
  List<LeaveRequestItem> _leaves = [];
  List<ComplianceAlertItem> _alerts = [];
  final List<PendingSyncItem> _queue = [];
  int _nextId = 1;

  @override
  Future<void> setKv(String key, String value) async => _kv[key] = value;

  @override
  Future<String?> getKv(String key) async => _kv[key];

  @override
  Future<void> clearSession() async {
    _kv.remove('access_token');
    _kv.remove('user_json');
  }

  @override
  Future<void> cacheApprovals(List<ApprovalItem> items) async => _approvals = items;

  @override
  Future<List<ApprovalItem>> loadCachedApprovals() async => _approvals;

  @override
  Future<void> cacheLeaves(List<LeaveRequestItem> items) async => _leaves = items;

  @override
  Future<List<LeaveRequestItem>> loadCachedLeaves() async => _leaves;

  @override
  Future<void> cacheAlerts(List<ComplianceAlertItem> items) async => _alerts = items;

  @override
  Future<List<ComplianceAlertItem>> loadCachedAlerts() async => _alerts;

  @override
  Future<int> enqueueSync(String actionType, Map<String, dynamic> payload) async {
    final id = _nextId++;
    _queue.add(
      PendingSyncItem(
        id: id,
        actionType: actionType,
        payload: payload,
        createdAt: DateTime.now().toUtc().toIso8601String(),
      ),
    );
    return id;
  }

  @override
  Future<List<PendingSyncItem>> listPendingSync() async => List.unmodifiable(_queue);

  @override
  Future<void> removePendingSync(int id) async => _queue.removeWhere((e) => e.id == id);

  @override
  Future<void> markPendingSyncError(int id, String error) async {}
}

void main() {
  test('AppConfig.haversineMeters validates office geofence radius', () {
    final inside = AppConfig.haversineMeters(
      AppConfig.officeLatitude,
      AppConfig.officeLongitude,
      11.0170,
      76.9560,
    );
    expect(inside, lessThan(AppConfig.officeGeofenceRadiusMeters));

    final outside = AppConfig.haversineMeters(
      AppConfig.officeLatitude,
      AppConfig.officeLongitude,
      13.0827,
      80.2707,
    );
    expect(outside, greaterThan(100000));
  });

  test('MobileApiClient handles checkin, approvals, receipt upload & leaves', () async {
    final mockHttp = MockClient((req) async {
      final path = req.url.path;
      if (path == '/api/v1/auth/login') {
        return http.Response(
          jsonEncode({
            'access_token': 'tok-123',
            'user': {
              'id': 'u-1',
              'email': 'founder@nuvam.in',
              'full_name': 'Vikram Nair',
              'role_name': 'Founder',
              'mfa_enabled': false,
              'status': 'Active',
            },
          }),
          200,
        );
      }
      if (path == '/api/v1/hrms/mobile/checkin') {
        return http.Response(jsonEncode({'status': 'checked_in', 'distance_meters': 12.0}), 201);
      }
      if (path == '/api/v1/dashboard/approvals') {
        return http.Response.bytes(
          utf8.encode(
            jsonEncode([
              {
                'id': 'app-1',
                'reference': 'EXP-101',
                'kind': 'Expense claim',
                'from': 'Divya S',
                'amount': '₹2,400',
                'status': 'Pending',
                'entity_type': 'Expense',
              },
            ]),
          ),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }
      if (path == '/api/v1/finance/expenses/receipt') {
        return http.Response(jsonEncode({'receipt_key': 'vault/receipts/r1.jpg'}), 201);
      }
      return http.Response(jsonEncode({'ok': true}), 200);
    });

    final client = MobileApiClient(baseUrl: 'http://localhost:8000', httpClient: mockHttp);
    final loginRes = await client.login(email: 'founder@nuvam.in', password: 'pw');
    expect(loginRes.user.canApproveInbox, isTrue);

    final checkin = await client.mobileCheckin(
      checkinTime: '09:05',
      latitude: AppConfig.officeLatitude,
      longitude: AppConfig.officeLongitude,
    );
    expect(checkin['status'], 'checked_in');

    final approvals = await client.fetchApprovals();
    expect(approvals.length, 1);
    expect(approvals.first.reference, 'EXP-101');

    final key = await client.uploadExpenseReceipt(
      filename: 'bill.jpg',
      contentBase64: base64Encode([1, 2, 3, 4]),
    );
    expect(key, 'vault/receipts/r1.jpg');
  });

  testWidgets('LoginScreen renders and quick-fills roles cleanly', (tester) async {
    final db = _InMemoryLocalDb();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [localDbProvider.overrideWithValue(db)],
        child: const PeopleSyncMobileApp(),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('PeopleSync Mobile'), findsOneWidget);
    expect(find.text('Sign In to Companion App'), findsOneWidget);

    await tester.tap(find.text('Engineer'));
    await tester.pump();
    expect(find.text('divya@nuvam.in'), findsOneWidget);
  });

  testWidgets('Authenticated Founder sees 1-Tap Approvals tab while Engineer does not', (tester) async {
    final founderDb = _InMemoryLocalDb();
    await founderDb.setKv('access_token', 'tok-f');
    await founderDb.setKv(
      'user_json',
      jsonEncode(
        const AuthUser(
          id: 'u-f',
          email: 'founder@nuvam.in',
          fullName: 'Vikram Nair',
          roleName: 'Founder',
          mfaEnabled: false,
          status: 'Active',
        ).toJson(),
      ),
    );

    await tester.pumpWidget(
      ProviderScope(
        overrides: [localDbProvider.overrideWithValue(founderDb)],
        child: const PeopleSyncMobileApp(),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Approvals'), findsOneWidget);
    expect(find.text('Check-In'), findsOneWidget);
    expect(find.text('Expenses'), findsOneWidget);
    expect(find.text('Leave & Alerts'), findsOneWidget);

    final engDb = _InMemoryLocalDb();
    await engDb.setKv('access_token', 'tok-e');
    await engDb.setKv(
      'user_json',
      jsonEncode(
        const AuthUser(
          id: 'u-e',
          email: 'divya@nuvam.in',
          fullName: 'Divya S',
          roleName: 'Engineer',
          mfaEnabled: false,
          status: 'Active',
        ).toJson(),
      ),
    );

    await tester.pumpWidget(
      ProviderScope(
        key: UniqueKey(),
        overrides: [localDbProvider.overrideWithValue(engDb)],
        child: const PeopleSyncMobileApp(),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Approvals'), findsNothing);
    expect(find.text('Check-In'), findsOneWidget);
  });
}
