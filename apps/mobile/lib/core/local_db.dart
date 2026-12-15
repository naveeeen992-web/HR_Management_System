import 'dart:convert';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

import 'models.dart';

class LocalDb {
  LocalDb({this.factoryOverride, this.customDbPath});

  final DatabaseFactory? factoryOverride;
  final String? customDbPath;
  Database? _db;

  Future<Database> get database async {
    if (_db != null && _db!.isOpen) return _db!;
    final factory = factoryOverride ?? databaseFactory;
    final dbPath = customDbPath ?? p.join(await factory.getDatabasesPath(), 'peoplesync_mobile.db');
    _db = await factory.openDatabase(
      dbPath,
      options: OpenDatabaseOptions(
        version: 1,
        onCreate: (db, _) async {
          await db.execute(
            'CREATE TABLE session_kv (key TEXT PRIMARY KEY, value TEXT NOT NULL)',
          );
          await db.execute(
            'CREATE TABLE cached_approvals (id TEXT PRIMARY KEY, payload_json TEXT NOT NULL)',
          );
          await db.execute(
            'CREATE TABLE cached_leaves (id TEXT PRIMARY KEY, payload_json TEXT NOT NULL)',
          );
          await db.execute(
            'CREATE TABLE cached_alerts (id TEXT PRIMARY KEY, payload_json TEXT NOT NULL)',
          );
          await db.execute(
            'CREATE TABLE pending_sync ('
            'id INTEGER PRIMARY KEY AUTOINCREMENT, '
            'action_type TEXT NOT NULL, '
            'payload_json TEXT NOT NULL, '
            'created_at TEXT NOT NULL, '
            'attempts INTEGER NOT NULL DEFAULT 0, '
            'last_error TEXT NOT NULL DEFAULT ""'
            ')',
          );
        },
      ),
    );
    return _db!;
  }

  Future<void> close() async {
    if (_db != null && _db!.isOpen) {
      await _db!.close();
      _db = null;
    }
  }

  Future<void> setKv(String key, String value) async {
    final db = await database;
    await db.insert(
      'session_kv',
      {'key': key, 'value': value},
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<String?> getKv(String key) async {
    final db = await database;
    final rows = await db.query('session_kv', where: 'key = ?', whereArgs: [key], limit: 1);
    if (rows.isEmpty) return null;
    return rows.first['value'] as String?;
  }

  Future<void> clearSession() async {
    final db = await database;
    await db.delete('session_kv', where: 'key IN (?, ?)', whereArgs: ['access_token', 'user_json']);
  }

  Future<void> cacheApprovals(List<ApprovalItem> items) async {
    final db = await database;
    final batch = db.batch();
    batch.delete('cached_approvals');
    for (final it in items) {
      batch.insert('cached_approvals', {'id': it.id, 'payload_json': jsonEncode(it.toJson())});
    }
    await batch.commit(noResult: true);
  }

  Future<List<ApprovalItem>> loadCachedApprovals() async {
    final db = await database;
    final rows = await db.query('cached_approvals');
    return rows
        .map((r) => ApprovalItem.fromJson(jsonDecode(r['payload_json'] as String) as Map<String, dynamic>))
        .toList();
  }

  Future<void> cacheLeaves(List<LeaveRequestItem> items) async {
    final db = await database;
    final batch = db.batch();
    batch.delete('cached_leaves');
    for (final it in items) {
      batch.insert('cached_leaves', {'id': it.id, 'payload_json': jsonEncode(it.toJson())});
    }
    await batch.commit(noResult: true);
  }

  Future<List<LeaveRequestItem>> loadCachedLeaves() async {
    final db = await database;
    final rows = await db.query('cached_leaves');
    return rows
        .map((r) => LeaveRequestItem.fromJson(jsonDecode(r['payload_json'] as String) as Map<String, dynamic>))
        .toList();
  }

  Future<void> cacheAlerts(List<ComplianceAlertItem> items) async {
    final db = await database;
    final batch = db.batch();
    batch.delete('cached_alerts');
    for (final it in items) {
      batch.insert('cached_alerts', {'id': it.id, 'payload_json': jsonEncode(it.toJson())});
    }
    await batch.commit(noResult: true);
  }

  Future<List<ComplianceAlertItem>> loadCachedAlerts() async {
    final db = await database;
    final rows = await db.query('cached_alerts');
    return rows
        .map((r) => ComplianceAlertItem.fromJson(jsonDecode(r['payload_json'] as String) as Map<String, dynamic>))
        .toList();
  }

  Future<int> enqueueSync(String actionType, Map<String, dynamic> payload) async {
    final db = await database;
    return db.insert('pending_sync', {
      'action_type': actionType,
      'payload_json': jsonEncode(payload),
      'created_at': DateTime.now().toUtc().toIso8601String(),
      'attempts': 0,
      'last_error': '',
    });
  }

  Future<List<PendingSyncItem>> listPendingSync() async {
    final db = await database;
    final rows = await db.query('pending_sync', orderBy: 'id ASC');
    return rows
        .map(
          (r) => PendingSyncItem(
            id: (r['id'] as num).toInt(),
            actionType: r['action_type'] as String,
            payload: jsonDecode(r['payload_json'] as String) as Map<String, dynamic>,
            createdAt: r['created_at'] as String,
            attempts: (r['attempts'] as num?)?.toInt() ?? 0,
            lastError: (r['last_error'] as String?) ?? '',
          ),
        )
        .toList();
  }

  Future<void> removePendingSync(int id) async {
    final db = await database;
    await db.delete('pending_sync', where: 'id = ?', whereArgs: [id]);
  }

  Future<void> markPendingSyncError(int id, String error) async {
    final db = await database;
    await db.rawUpdate(
      'UPDATE pending_sync SET attempts = attempts + 1, last_error = ? WHERE id = ?',
      [error, id],
    );
  }
}
