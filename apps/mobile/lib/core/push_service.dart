import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

class PushAlertService {
  final FlutterLocalNotificationsPlugin _notifications = FlutterLocalNotificationsPlugin();
  WebSocketChannel? _channel;
  bool _initialized = false;

  Future<void> init() async {
    if (_initialized || kIsWeb) return;
    const androidInit = AndroidInitializationSettings('@mipmap/ic_launcher');
    const iosInit = DarwinInitializationSettings();
    try {
      await _notifications.initialize(
        const InitializationSettings(android: androidInit, iOS: iosInit),
      );
      _initialized = true;
    } catch (_) {
      // Safe fallback in headless unit/widget test environments without platform channels.
    }
  }

  Future<void> showLocalPush({
    required String title,
    required String body,
    int id = 1001,
  }) async {
    if (!_initialized) await init();
    if (!_initialized) return;
    try {
      const details = NotificationDetails(
        android: AndroidNotificationDetails(
          'peoplesync_compliance_sla',
          'Compliance & SLA Alerts',
          channelDescription: 'Statutory compliance reminders and Founder SLA alerts',
          importance: Importance.high,
          priority: Priority.high,
        ),
        iOS: DarwinNotificationDetails(),
      );
      await _notifications.show(id, title, body, details);
    } catch (_) {
      // Ignore in test runtimes
    }
  }

  void connectEvents(
    Uri wsUri, {
    required void Function(String eventType, Map<String, dynamic> payload) onEvent,
  }) {
    disconnect();
    try {
      _channel = WebSocketChannel.connect(wsUri);
      _channel!.stream.listen(
        (raw) {
          try {
            final parsed = jsonDecode(raw.toString()) as Map<String, dynamic>;
            final type = (parsed['type'] ?? 'event').toString();
            final payload = parsed['payload'] is Map<String, dynamic>
                ? parsed['payload'] as Map<String, dynamic>
                : <String, dynamic>{};
            onEvent(type, payload);
            if (type.contains('alert') || type.contains('approval') || type.contains('burn')) {
              unawaitedNotification(
                title: 'PeopleSync · $type',
                body: payload.isEmpty ? 'Compliance or SLA update received' : jsonEncode(payload),
              );
            }
          } catch (_) {}
        },
        onError: (_) {},
      );
    } catch (_) {}
  }

  void unawaitedNotification({required String title, required String body}) {
    showLocalPush(title: title, body: body);
  }

  void disconnect() {
    _channel?.sink.close();
    _channel = null;
  }
}
