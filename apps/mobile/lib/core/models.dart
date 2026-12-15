class AuthUser {
  const AuthUser({
    required this.id,
    required this.email,
    required this.fullName,
    required this.roleName,
    required this.mfaEnabled,
    required this.status,
  });

  final String id;
  final String email;
  final String fullName;
  final String roleName;
  final bool mfaEnabled;
  final String status;

  bool get canApproveInbox =>
      roleName == 'Founder' || roleName == 'Admin' || roleName == 'Operations' || roleName == 'Finance';

  factory AuthUser.fromJson(Map<String, dynamic> json) {
    return AuthUser(
      id: (json['id'] ?? '').toString(),
      email: (json['email'] ?? '').toString(),
      fullName: (json['full_name'] ?? '').toString(),
      roleName: (json['role_name'] ?? 'Engineer').toString(),
      mfaEnabled: json['mfa_enabled'] == true,
      status: (json['status'] ?? 'Active').toString(),
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'email': email,
    'full_name': fullName,
    'role_name': roleName,
    'mfa_enabled': mfaEnabled,
    'status': status,
  };
}

class ApprovalItem {
  const ApprovalItem({
    required this.id,
    required this.reference,
    required this.kind,
    required this.from,
    required this.amount,
    required this.status,
    required this.entityType,
  });

  final String id;
  final String reference;
  final String kind;
  final String from;
  final String amount;
  final String status;
  final String entityType;

  factory ApprovalItem.fromJson(Map<String, dynamic> json) {
    return ApprovalItem(
      id: (json['id'] ?? '').toString(),
      reference: (json['reference'] ?? '').toString(),
      kind: (json['kind'] ?? 'Approval').toString(),
      from: (json['from'] ?? '').toString(),
      amount: (json['amount'] ?? '—').toString(),
      status: (json['status'] ?? 'Pending').toString(),
      entityType: (json['entity_type'] ?? '').toString(),
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'reference': reference,
    'kind': kind,
    'from': from,
    'amount': amount,
    'status': status,
    'entity_type': entityType,
  };
}

class LeaveRequestItem {
  const LeaveRequestItem({
    required this.id,
    required this.reference,
    required this.employeeName,
    required this.leaveType,
    required this.days,
    required this.dateLabel,
    required this.projectTeam,
    required this.status,
    required this.overlapWarning,
  });

  final String id;
  final String reference;
  final String employeeName;
  final String leaveType;
  final int days;
  final String dateLabel;
  final String projectTeam;
  final String status;
  final bool overlapWarning;

  factory LeaveRequestItem.fromJson(Map<String, dynamic> json) {
    return LeaveRequestItem(
      id: (json['id'] ?? '').toString(),
      reference: (json['reference'] ?? '').toString(),
      employeeName: (json['employee_name'] ?? '').toString(),
      leaveType: (json['leave_type'] ?? 'Casual').toString(),
      days: (json['days'] as num?)?.toInt() ?? 1,
      dateLabel: (json['date_label'] ?? '').toString(),
      projectTeam: (json['project_team'] ?? 'Core Engineering').toString(),
      status: (json['status'] ?? 'Pending').toString(),
      overlapWarning: json['overlap_warning'] == true,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'reference': reference,
    'employee_name': employeeName,
    'leave_type': leaveType,
    'days': days,
    'date_label': dateLabel,
    'project_team': projectTeam,
    'status': status,
    'overlap_warning': overlapWarning,
  };
}

class ComplianceAlertItem {
  const ComplianceAlertItem({
    required this.id,
    required this.title,
    required this.category,
    required this.moduleId,
    required this.isRead,
  });

  final String id;
  final String title;
  final String category;
  final int moduleId;
  final bool isRead;

  ComplianceAlertItem copyWith({bool? isRead}) => ComplianceAlertItem(
    id: id,
    title: title,
    category: category,
    moduleId: moduleId,
    isRead: isRead ?? this.isRead,
  );

  factory ComplianceAlertItem.fromJson(Map<String, dynamic> json) {
    return ComplianceAlertItem(
      id: (json['id'] ?? '').toString(),
      title: (json['title'] ?? '').toString(),
      category: (json['category'] ?? 'Compliance').toString(),
      moduleId: (json['module_id'] as num?)?.toInt() ?? 7,
      isRead: json['is_read'] == true,
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'title': title,
    'category': category,
    'module_id': moduleId,
    'is_read': isRead,
  };
}

class PendingSyncItem {
  const PendingSyncItem({
    required this.id,
    required this.actionType,
    required this.payload,
    required this.createdAt,
    this.attempts = 0,
    this.lastError = '',
  });

  final int id;
  final String actionType;
  final Map<String, dynamic> payload;
  final String createdAt;
  final int attempts;
  final String lastError;
}
