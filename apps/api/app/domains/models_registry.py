"""Import all domain SQLAlchemy models so Base.metadata registers every table across all 10 schemas."""

from app.domains.compliance.models import (  # noqa: F401
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
)
from app.domains.crm.models import (  # noqa: F401
    Contract,
    CrmAccount,
    Deal,
    InteractionLog,
    Quotation,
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
    AttendanceLog,
    EmployeeProfile,
    LeaveRequest,
    OKR,
    PolicyAcknowledgment,
)
from app.domains.iam_audit.models import (  # noqa: F401
    AuditLog,
    AutomationRule,
    NotificationItem,
    Role,
    RolePermission,
    User,
    UserSession,
    WebhookDelivery,
)
from app.domains.infra.models import (  # noqa: F401
    CloudResource,
    DomainSslLicense,
    HardwareAsset,
    Incident,
    SecretMetadata,
    ServerGpuNode,
)
from app.domains.internships.models import (  # noqa: F401
    Applicant,
    Certificate,
    Cohort,
    Intern,
    InternStandup,
    MentorReview,
)
from app.domains.kb.models import (  # noqa: F401
    AdrRecord,
    MeetingMinuteAction,
    SopItem,
    WikiPage,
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

