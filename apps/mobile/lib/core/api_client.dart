import 'dart:convert';
import 'package:http/http.dart' as http;

import 'config.dart';
import 'models.dart';

class ApiException implements Exception {
  const ApiException(this.statusCode, this.message);
  final int statusCode;
  final String message;

  @override
  String toString() => 'HTTP $statusCode: $message';
}

class MobileApiClient {
  MobileApiClient({
    String? baseUrl,
    http.Client? httpClient,
    this.token,
  }) : baseUrl = (baseUrl ?? AppConfig.defaultBaseUrl).replaceAll(RegExp(r'/$'), ''),
       _http = httpClient ?? http.Client();

  String baseUrl;
  String? token;
  final http.Client _http;

  Uri wsEventsUri() {
    final parsed = Uri.parse(baseUrl);
    final scheme = parsed.scheme == 'https' ? 'wss' : 'ws';
    return parsed.replace(scheme: scheme, path: '/ws/events');
  }

  Map<String, String> _headers({bool withJson = true}) {
    final h = <String, String>{};
    if (withJson) h['Content-Type'] = 'application/json';
    if (token != null && token!.isNotEmpty) {
      h['Authorization'] = 'Bearer $token';
    }
    return h;
  }

  dynamic _decode(http.Response res) {
    final body = res.body.isEmpty ? <String, dynamic>{} : jsonDecode(res.body);
    if (res.statusCode < 200 || res.statusCode >= 300) {
      final msg = body is Map<String, dynamic> && body['detail'] != null
          ? body['detail'].toString()
          : 'Request failed (${res.statusCode})';
      throw ApiException(res.statusCode, msg);
    }
    return body;
  }

  Future<({String accessToken, AuthUser user})> login({
    required String email,
    required String password,
    String? totpCode,
  }) async {
    final res = await _http.post(
      Uri.parse('$baseUrl/api/v1/auth/login'),
      headers: _headers(),
      body: jsonEncode({
        'email': email.trim(),
        'password': password,
        if (totpCode != null && totpCode.trim().isNotEmpty) 'totp_code': totpCode.trim(),
      }),
    );
    final data = _decode(res) as Map<String, dynamic>;
    final accessToken = (data['access_token'] ?? '').toString();
    token = accessToken;
    return (
      accessToken: accessToken,
      user: AuthUser.fromJson(data['user'] as Map<String, dynamic>),
    );
  }

  Future<Map<String, dynamic>> mobileCheckin({
    required String checkinTime,
    required double latitude,
    required double longitude,
    String? wifiBssid,
    bool biometricVerified = true,
    String source = 'MOBILE_GEO',
    String? offlineRecordedAt,
  }) async {
    final res = await _http.post(
      Uri.parse('$baseUrl/api/v1/hrms/mobile/checkin'),
      headers: _headers(),
      body: jsonEncode({
        'checkin_time': checkinTime,
        'latitude': latitude,
        'longitude': longitude,
        if (wifiBssid != null && wifiBssid.trim().isNotEmpty) 'wifi_bssid': wifiBssid.trim(),
        'biometric_verified': biometricVerified,
        'source': source,
        'offline_recorded_at': ?offlineRecordedAt,
      }),
    );
    return _decode(res) as Map<String, dynamic>;
  }

  Future<List<ApprovalItem>> fetchApprovals() async {
    final res = await _http.get(
      Uri.parse('$baseUrl/api/v1/dashboard/approvals'),
      headers: _headers(withJson: false),
    );
    final list = _decode(res) as List<dynamic>;
    return list.map((e) => ApprovalItem.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Map<String, dynamic>> decideApproval(String itemId, String decision) async {
    final res = await _http.post(
      Uri.parse('$baseUrl/api/v1/dashboard/approvals/${Uri.encodeComponent(itemId)}/decision'),
      headers: _headers(),
      body: jsonEncode({'decision': decision}),
    );
    return _decode(res) as Map<String, dynamic>;
  }

  Future<String> uploadExpenseReceipt({
    required String filename,
    required String contentBase64,
    String contentType = 'image/jpeg',
  }) async {
    final res = await _http.post(
      Uri.parse('$baseUrl/api/v1/finance/expenses/receipt'),
      headers: _headers(),
      body: jsonEncode({
        'filename': filename,
        'content_base64': contentBase64,
        'content_type': contentType,
      }),
    );
    final data = _decode(res) as Map<String, dynamic>;
    return (data['receipt_key'] ?? '').toString();
  }

  Future<Map<String, dynamic>> submitExpense({
    required String category,
    required String costCenter,
    required double amount,
    String expenseType = 'CLAIM',
    String vendorGstin = '',
    double inputGstAmount = 0.0,
    bool hasTaxInvoice = true,
    String receiptKey = '',
  }) async {
    final res = await _http.post(
      Uri.parse('$baseUrl/api/v1/finance/expenses'),
      headers: _headers(),
      body: jsonEncode({
        'category': category,
        'cost_center': costCenter,
        'amount': amount.toStringAsFixed(2),
        'expense_type': expenseType,
        'vendor_gstin': vendorGstin,
        'input_gst_amount': inputGstAmount.toStringAsFixed(2),
        'has_tax_invoice': hasTaxInvoice,
        'receipt_key': receiptKey,
      }),
    );
    return _decode(res) as Map<String, dynamic>;
  }

  Future<List<LeaveRequestItem>> fetchLeaves() async {
    final res = await _http.get(
      Uri.parse('$baseUrl/api/v1/hrms/leaves'),
      headers: _headers(withJson: false),
    );
    final list = _decode(res) as List<dynamic>;
    return list.map((e) => LeaveRequestItem.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Map<String, dynamic>> submitLeave({
    required String leaveType,
    required int days,
    required String dateLabel,
    String projectTeam = 'Core Engineering',
  }) async {
    final res = await _http.post(
      Uri.parse('$baseUrl/api/v1/hrms/leaves'),
      headers: _headers(),
      body: jsonEncode({
        'leave_type': leaveType,
        'days': days,
        'date_label': dateLabel,
        'project_team': projectTeam,
      }),
    );
    return _decode(res) as Map<String, dynamic>;
  }

  Future<List<ComplianceAlertItem>> fetchAlerts() async {
    final res = await _http.get(
      Uri.parse('$baseUrl/api/v1/admin/notifications'),
      headers: _headers(withJson: false),
    );
    final list = _decode(res) as List<dynamic>;
    return list.map((e) => ComplianceAlertItem.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<void> markAlertRead(String alertId) async {
    final res = await _http.post(
      Uri.parse('$baseUrl/api/v1/admin/notifications/${Uri.encodeComponent(alertId)}/read'),
      headers: _headers(),
    );
    _decode(res);
  }
}
