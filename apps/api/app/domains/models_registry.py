"""Import all domain SQLAlchemy models so Base.metadata registers every table across all 10 schemas."""

from app.domains.compliance.models import (  # noqa: F401
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
    VaultFile,
)
from app.domains.crm.models import (  # noqa: F401
    Contact,
    Contract,
    CrmAccount,
    Deal,
    InteractionLog,
    Quotation,
    QuotationItem,
)
from app.domains.finance.models import (  # noqa: F401
    Account,
    BankStatementLine,
    CreditNote,
    Expense,
    GrantLedger,
    Invoice,
    InvoiceItem,
    JournalEntry,
    JournalLine,
    Payment,
    PayrollRun,
    Payslip,
)
from app.domains.hrms.models import (  # noqa: F401
    AppraisalReview,
    AttendanceLock,
    AttendanceLog,
    AttendanceRegularization,
    EmployeeProfile,
    Holiday,
    LeaveRequest,
    LeaveType,
    OKR,
    PolicyAcknowledgment,
    UserPolicyAcceptance,
)
from app.domains.iam_audit.models import (  # noqa: F401
    AuditLog,
    AutomationRule,
    BackupSnapshot,
    NotificationItem,
    Role,
    RolePermission,
    User,
    UserSession,
    WebhookDelivery,
)
from app.domains.infra.models import (  # noqa: F401
    AssetAssignment,
    CloudResource,
    DomainSslLicense,
    HardwareAsset,
    Incident,
    SaasLicense,
    SecretMetadata,
    ServerGpuNode,
)
from app.domains.internships.models import (  # noqa: F401
    Applicant,
    Certificate,
    Cohort,
    Intern,
    InternStandup,
    InterviewScorecard,
    MentorReview,
)
from app.domains.kb.models import (  # noqa: F401
    AdrRecord,
    BrandAsset,
    MeetingMinuteAction,
    SopItem,
    WikiPage,
    WikiRevision,
)
from app.domains.projects.models import (  # noqa: F401
    BugReport,
    ChangeRequest,
    Milestone,
    Project,
    Release,
    RiceFeature,
    RoadmapItem,
    Sprint,
    Task,
    TaskComment,
    TimeLog,
)

