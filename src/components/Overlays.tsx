import { useEffect, useRef, useState } from 'react';
import { RBAC_MODULES } from '../data/rbac';
import type { AccessLevel, ApprovalCommentEntry, DrawerState, ScorecardEntry } from '../types/nuvamos';
import { Badge } from './Badge';

export interface CommandItem {
  label: string;
  category: string;
  action: () => void;
}

export function SlideOverDrawer({
  drawer,
  onClose,
  onToast,
  onApproveAction,
  onCreateSubmit,
  onAddComment,
  onEscalate,
  onRecordPayment,
  onCreditNote,
  onDownloadDocument,
  onRunPayroll,
  onSignoffMilestone,
  onDecideCr,
  onUpdateBugStatus,
  onSignoffRelease,
  onSaveTaskPr,
  onAddTaskComment,
  onSubmitScorecard,
  onConvertApplicant,
  onSaveInternDocs,
  onEsignIntern,
  onActivateIntern,
  onSubmitReview,
  onDownloadInternPdf,
  onOpenVerifyCert,
  onUpdateEmployeeKyc,
  onDownloadRelievingPdf,
  onSubmitAppraisal,
  onAddAccountContact,
  onGeneratePortalLink,
  onOpenPortalToken,
  onUpdateDealProb,
  onMarkDealWon,
  onDownloadQuotationPdf,
  onImportLeadsCsv,
  onUpdateObligation,
  onSaveTrancheArtifacts,
  onDispatchTranche,
  onUploadVaultFile,
  onGenerateVaultShare,
  onCreateGrant,
  onCreatePartner,
  onAssignAsset,
  onReturnAsset,
  onDownloadAssetHandoverPdf,
  onCreateIncident,
  onUpdateIncident,
  onRotateSecret,
  onCreateAdr,
  onUpdateAdr,
  onInviteUser,
  onForceResetPassword,
  onUpdateUserStatus,
  onRevokeSession,
  onKillUserSessions,
  onCreateCustomRole,
  onSetup2fa,
  onEnable2fa,
  onDisable2fa,
}: {
  drawer: DrawerState | null;
  onClose: () => void;
  onToast: (msg: string) => void;
  onApproveAction: (tableId: string, rowIndex: number, status: 'Approved' | 'Rejected') => void;
  onCreateSubmit: (formType: string, title: string, costCenter: string, amountOrDate: string) => void;
  onAddComment?: (itemId: string, comment: string) => Promise<void> | void;
  onEscalate?: (payload: {
    entity_type: 'milestone' | 'project' | 'task';
    entity_title: string;
    project_name: string;
    note: string;
    severity: 'Amber' | 'Red';
  }) => Promise<void> | void;
  onRecordPayment?: (
    invoiceId: string,
    payload: { amount: number; payment_mode: 'UPI' | 'NEFT' | 'RTGS' | 'CHEQUE'; utr_reference?: string },
  ) => Promise<void> | void;
  onCreditNote?: (invoiceId: string, payload: { reason: string; subtotal: number }) => Promise<void> | void;
  onDownloadDocument?: (kind: 'invoice' | 'payslip' | 'grant-csv' | 'gst-pack', id?: string) => Promise<void> | void;
  onRunPayroll?: (periodLabel: string) => Promise<void> | void;
  onSignoffMilestone?: (milestoneId: string) => Promise<void> | void;
  onDecideCr?: (crId: string, decision: 'Approved' | 'Rejected') => Promise<void> | void;
  onUpdateBugStatus?: (bugId: string, status: 'Open' | 'In Progress' | 'Resolved' | 'Done') => Promise<void> | void;
  onSignoffRelease?: (releaseId: string, notes: string) => Promise<void> | void;
  onSaveTaskPr?: (taskCode: string, prUrl: string) => Promise<void> | void;
  onAddTaskComment?: (taskCode: string, body: string) => Promise<void> | void;
  onSubmitScorecard?: (
    applicantId: string,
    payload: {
      technical_score: number;
      problem_solving_score: number;
      communication_score: number;
      recommendation: 'Strong Hire' | 'Hire' | 'Hold' | 'No Hire';
      notes: string;
    },
  ) => Promise<void> | void;
  onConvertApplicant?: (applicantId: string) => Promise<void> | void;
  onSaveInternDocs?: (internId: string, payload: { github_handle: string; noc_uploaded: boolean }) => Promise<void> | void;
  onEsignIntern?: (internId: string) => Promise<void> | void;
  onActivateIntern?: (internId: string) => Promise<void> | void;
  onSubmitReview?: (payload: {
    intern_name: string;
    code_quality: number;
    punctuality: number;
    problem_solving: number;
    ownership: number;
    notes: string;
  }) => Promise<void> | void;
  onDownloadInternPdf?: (internId: string, kind: 'offer-nda-pdf' | 'performance-report') => Promise<void> | void;
  onOpenVerifyCert?: (certCode: string) => void;
  onUpdateEmployeeKyc?: (
    empId: string,
    payload: {
      department?: string;
      phone?: string;
      emergency_contact?: string;
      bank_account_number?: string;
      ifsc_code?: string;
      pan_number?: string;
      aadhaar_number?: string;
    },
  ) => Promise<void> | void;
  onDownloadRelievingPdf?: (personName: string) => Promise<void> | void;
  onSubmitAppraisal?: (payload: {
    employee_name: string;
    period_label?: string;
    self_rating: number;
    self_notes: string;
    manager_rating?: number | null;
    manager_notes?: string;
    increment_pct?: number;
  }) => Promise<void> | void;
  onAddAccountContact?: (
    accountId: string,
    payload: { full_name: string; designation?: string; email?: string; phone?: string },
  ) => Promise<void> | void;
  onGeneratePortalLink?: (accountName: string) => Promise<void> | void;
  onOpenPortalToken?: (portalPath: string) => void;
  onUpdateDealProb?: (dealId: string, prob: number) => Promise<void> | void;
  onMarkDealWon?: (dealId: string) => Promise<void> | void;
  onDownloadQuotationPdf?: (quoteId: string) => Promise<void> | void;
  onImportLeadsCsv?: (payload: { csv_text: string; source: 'LinkedIn' | 'Apollo' | 'Crunchbase' | 'Auto' }) => Promise<void> | void;
  onUpdateObligation?: (obligationId: string, payload: { status: string; srn_arn?: string }) => Promise<void> | void;
  onSaveTrancheArtifacts?: (
    trancheId: string,
    payload: { uc_uploaded: boolean; soe_uploaded: boolean; audit_report_uploaded: boolean },
  ) => Promise<void> | void;
  onDispatchTranche?: (
    trancheId: string,
    payload: {
      tracking_id: string;
      status: string;
      uc_uploaded: boolean;
      soe_uploaded: boolean;
      audit_report_uploaded: boolean;
    },
  ) => Promise<void> | void;
  onUploadVaultFile?: (
    docId: string,
    payload: { filename: string; content_base64: string; content_type: string },
  ) => Promise<void> | void;
  onGenerateVaultShare?: (docId: string, fileId?: string, recipient?: string) => Promise<void> | void;
  onCreateGrant?: (payload: {
    name: string;
    scheme_code?: string;
    sanctioned_amount: number;
    company_match_pct?: number;
  }) => Promise<void> | void;
  onCreatePartner?: (payload: {
    partner_name: string;
    partner_type: string;
    contact_person: string;
    validity: string;
    bank_account_number: string;
    ifsc_code: string;
    cancelled_cheque_uploaded: boolean;
    cancelled_cheque_ref: string;
  }) => Promise<void> | void;
  onAssignAsset?: (assetId: string, payload: { holder_name: string; condition_notes?: string }) => Promise<void> | void;
  onReturnAsset?: (assetId: string) => Promise<void> | void;
  onDownloadAssetHandoverPdf?: (assetId: string) => Promise<void> | void;
  onCreateIncident?: (payload: {
    service_name: string;
    severity: 'Critical' | 'High' | 'Medium' | 'Low';
    mttr_label: string;
    root_cause: string;
    timeline_notes: string;
    action_items: string;
    status: 'Investigating' | 'Mitigated' | 'Resolved';
  }) => Promise<void> | void;
  onUpdateIncident?: (
    incidentId: string,
    payload: {
      severity?: 'Critical' | 'High' | 'Medium' | 'Low';
      mttr_label?: string;
      root_cause?: string;
      timeline_notes?: string;
      action_items?: string;
      status?: 'Investigating' | 'Mitigated' | 'Resolved';
    },
  ) => Promise<void> | void;
  onRotateSecret?: (secretId: string) => Promise<void> | void;
  onCreateAdr?: (payload: {
    code: string;
    title: string;
    status: string;
    date_label: string;
    author: string;
    context_md: string;
    decision_md: string;
    consequences_md: string;
  }) => Promise<void> | void;
  onUpdateAdr?: (
    adrId: string,
    payload: { title?: string; status?: string; context_md?: string; decision_md?: string; consequences_md?: string },
  ) => Promise<void> | void;
  onInviteUser?: (payload: {
    full_name: string;
    email: string;
    role_name: string;
    temporary_password?: string;
  }) => Promise<{ temporary_password: string } | void>;
  onForceResetPassword?: (userId: string) => Promise<{ temporary_password: string; sessions_revoked: number } | void>;
  onUpdateUserStatus?: (userId: string, status: 'Active' | 'Suspended' | 'Offboarded') => Promise<void> | void;
  onRevokeSession?: (sessionId: string) => Promise<void> | void;
  onKillUserSessions?: (userId: string) => Promise<void> | void;
  onCreateCustomRole?: (payload: {
    name: string;
    display_name: string;
    description?: string;
    permissions: AccessLevel[];
  }) => Promise<void> | void;
  onSetup2fa?: () => Promise<{ secret: string; otpauth_uri: string; mfa_enabled: boolean } | void>;
  onEnable2fa?: (code: string) => Promise<void> | void;
  onDisable2fa?: (password: string, code?: string) => Promise<void> | void;
}) {
  const [title, setTitle] = useState('');
  const [costCenter, setCostCenter] = useState('VisionGate');
  const [amountOrDate, setAmountOrDate] = useState('');
  const [notes, setNotes] = useState('');
  const [commentOpen, setCommentOpen] = useState(false);
  const [commentText, setCommentText] = useState('');
  const [localComments, setLocalComments] = useState<ApprovalCommentEntry[]>([]);
  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateNote, setEscalateNote] = useState('');
  const [escalateSeverity, setEscalateSeverity] = useState<'Red' | 'Amber'>('Red');
  const [payOpen, setPayOpen] = useState(false);
  const [payAmount, setPayAmount] = useState('');
  const [payMode, setPayMode] = useState<'UPI' | 'NEFT' | 'RTGS' | 'CHEQUE'>('NEFT');
  const [payUtr, setPayUtr] = useState('');
  const [cnOpen, setCnOpen] = useState(false);
  const [cnReason, setCnReason] = useState('Scope adjustment');
  const [cnSubtotal, setCnSubtotal] = useState('');
  const [taskPrInput, setTaskPrInput] = useState('');
  const [relSignoffNotes, setRelSignoffNotes] = useState('Production UAT signed off cleanly.');
  const [scTech, setScTech] = useState(4);
  const [scProb, setScProb] = useState(4);
  const [scComm, setScComm] = useState(4);
  const [scRec, setScRec] = useState<'Strong Hire' | 'Hire' | 'Hold' | 'No Hire'>('Hire');
  const [scNotes, setScNotes] = useState('');
  const [localScorecards, setLocalScorecards] = useState<ScorecardEntry[]>([]);
  const [ghHandle, setGhHandle] = useState('');
  const [nocUploaded, setNocUploaded] = useState(false);
  const [revOpen, setRevOpen] = useState(false);
  const [revCq, setRevCq] = useState(4);
  const [revPun, setRevPun] = useState(4);
  const [revPs, setRevPs] = useState(4);
  const [revOwn, setRevOwn] = useState(4);
  const [revNotes, setRevNotes] = useState('');
  const [kycOpen, setKycOpen] = useState(false);
  const [kycPan, setKycPan] = useState('');
  const [kycAadhaar, setKycAadhaar] = useState('');
  const [kycBank, setKycBank] = useState('');
  const [kycIfsc, setKycIfsc] = useState('');
  const [kycPhone, setKycPhone] = useState('');
  const [kycEmergency, setKycEmergency] = useState('');
  const [kycDept, setKycDept] = useState('');
  const [appSelfRating, setAppSelfRating] = useState(4);
  const [appSelfNotes, setAppSelfNotes] = useState('');
  const [appMgrRating, setAppMgrRating] = useState<string>('4');
  const [appMgrNotes, setAppMgrNotes] = useState('');
  const [appIncrement, setAppIncrement] = useState('12');
  const [ctOpen, setCtOpen] = useState(false);
  const [ctName, setCtName] = useState('');
  const [ctRole, setCtRole] = useState('');
  const [ctEmail, setCtEmail] = useState('');
  const [ctPhone, setCtPhone] = useState('');
  const [dealProb, setDealProb] = useState(25);
  const [csvSource, setCsvSource] = useState<'Auto' | 'LinkedIn' | 'Apollo' | 'Crunchbase'>('Auto');
  const [csvText, setCsvText] = useState(
    'Company,Deal Title,Value,Contact Name,Email,Designation\nCoimbatore Robotics,Vision Inspection Suite,9.5L,Arun Kumar,arun@cbr.in,CTO',
  );
  const [obStatus, setObStatus] = useState('Filed');
  const [obSrn, setObSrn] = useState('');
  const [trTrack, setTrTrack] = useState('');
  const [trUc, setTrUc] = useState(false);
  const [trSoe, setTrSoe] = useState(false);
  const [trAud, setTrAud] = useState(false);
  const [vaultRecipient, setVaultRecipient] = useState('External CA / Auditor');
  const [grantName, setGrantName] = useState('');
  const [grantCode, setGrantCode] = useState('EDII-TN');
  const [grantAmt, setGrantAmt] = useState('1500000');
  const [kpName, setKpName] = useState('');
  const [kpType, setKpType] = useState('College');
  const [kpContact, setKpContact] = useState('');
  const [kpValid, setKpValid] = useState('Jun 2028');
  const [kpBank, setKpBank] = useState('');
  const [kpIfsc, setKpIfsc] = useState('');
  const [kpChequeRef, setKpChequeRef] = useState('');
  const [kpChequeUp, setKpChequeUp] = useState(true);
  const [assetHolder, setAssetHolder] = useState('');
  const [assetNotes, setAssetNotes] = useState('Issued with charger & accessories');
  const [incService, setIncService] = useState('peoplesync.in');
  const [incSeverity, setIncSeverity] = useState<'Critical' | 'High' | 'Medium' | 'Low'>('High');
  const [incMttr, setIncMttr] = useState('In Progress');
  const [incRoot, setIncRoot] = useState('');
  const [incTimeline, setIncTimeline] = useState('');
  const [incActions, setIncActions] = useState('');
  const [incStatus, setIncStatus] = useState<'Investigating' | 'Mitigated' | 'Resolved'>('Investigating');
  const [adrCode, setAdrCode] = useState('ADR-014');
  const [adrTitle, setAdrTitle] = useState('');
  const [adrStatus, setAdrStatus] = useState('Proposed');
  const [adrContext, setAdrContext] = useState('');
  const [adrDecision, setAdrDecision] = useState('');
  const [adrConseq, setAdrConseq] = useState('');
  const [invName, setInvName] = useState('');
  const [invEmail, setInvEmail] = useState('');
  const [invRole, setInvRole] = useState('Engineer');
  const [invTempPw, setInvTempPw] = useState('');
  const [issuedTempPw, setIssuedTempPw] = useState<string | null>(null);
  const [crName, setCrName] = useState('');
  const [crDisplay, setCrDisplay] = useState('');
  const [crDesc, setCrDesc] = useState('');
  const [crPerms, setCrPerms] = useState<AccessLevel[]>(['N', 'S', 'R', 'N', 'S', 'N', 'N', 'R', 'R', 'N']);
  const [totpSetupInfo, setTotpSetupInfo] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [totpTokenInput, setTotpTokenInput] = useState('');
  const [totpPassInput, setTotpPassInput] = useState('');

  useEffect(() => {
    if (drawer?.type === 'form') {
      setTitle(drawer.formTitle ?? '');
      setCostCenter('VisionGate');
      setAmountOrDate('');
      setNotes('');
    }
    setCommentOpen(false);
    setCommentText('');
    setLocalComments(drawer?.comments ?? []);
    setEscalateOpen(false);
    setEscalateNote('');
    setEscalateSeverity('Red');
    setPayOpen(false);
    setPayAmount('');
    setPayMode('NEFT');
    setPayUtr('');
    setCnOpen(false);
    setCnReason('Scope adjustment');
    setCnSubtotal('');
    setTaskPrInput(drawer?.taskPrUrl ?? '');
    setRelSignoffNotes('Production UAT signed off cleanly.');
    setLocalScorecards(drawer?.scorecards ?? []);
    setScNotes('');
    setGhHandle(drawer?.internDetail?.github_handle ?? '');
    setNocUploaded(Boolean(drawer?.internDetail?.noc_uploaded));
    setRevOpen(false);
    setRevNotes('');
    setKycOpen(false);
    setKycPan('');
    setKycAadhaar('');
    setKycBank('');
    setKycIfsc(drawer?.employee360?.ifsc_code ?? '');
    setKycPhone(drawer?.employee360?.phone ?? '');
    setKycEmergency(drawer?.employee360?.emergency_contact ?? '');
    setKycDept(drawer?.employee360?.department ?? '');
    setAppSelfRating(drawer?.appraisalDetail?.self_rating ?? 4);
    setAppSelfNotes(drawer?.appraisalDetail?.self_notes ?? '');
    setAppMgrRating(drawer?.appraisalDetail?.manager_rating != null ? String(drawer.appraisalDetail.manager_rating) : '');
    setAppMgrNotes(drawer?.appraisalDetail?.manager_notes ?? '');
    setAppIncrement(String(drawer?.appraisalDetail?.increment_pct ?? 10));
    setCtOpen(false);
    setCtName('');
    setCtRole('');
    setCtEmail('');
    setCtPhone('');
    setDealProb(drawer?.dealDetail?.probability_pct ?? 25);
    setObStatus(drawer?.obligationDetail?.status ?? 'Filed');
    setObSrn(drawer?.obligationDetail?.srn_arn === '—' ? '' : drawer?.obligationDetail?.srn_arn ?? '');
    setTrTrack(drawer?.trancheDetail?.tracking_id === '—' ? '' : drawer?.trancheDetail?.tracking_id ?? '');
    setTrUc(Boolean(drawer?.trancheDetail?.uc_uploaded));
    setTrSoe(Boolean(drawer?.trancheDetail?.soe_uploaded));
    setTrAud(Boolean(drawer?.trancheDetail?.audit_report_uploaded));
    setVaultRecipient('External CA / Auditor');
    setGrantName('');
    setGrantCode('EDII-TN');
    setGrantAmt('1500000');
    setKpName('');
    setKpContact('');
    setKpBank('');
    setKpIfsc('');
    setKpChequeRef('');
    setAssetHolder(drawer?.assetDetail?.holder_name === 'IT Custody' ? '' : drawer?.assetDetail?.holder_name ?? '');
    setAssetNotes('Issued with charger & accessories');
    setIncService(drawer?.incidentDetail?.service_name ?? 'COXBIT Portal');
    setIncSeverity((drawer?.incidentDetail?.severity as 'Critical' | 'High' | 'Medium' | 'Low') ?? 'High');
    setIncMttr(drawer?.incidentDetail?.mttr_label ?? 'In Progress');
    setIncRoot(drawer?.incidentDetail?.root_cause ?? '');
    setIncTimeline(drawer?.incidentDetail?.timeline_notes ?? '');
    setIncActions(drawer?.incidentDetail?.action_items ?? '');
    setIncStatus((drawer?.incidentDetail?.status as 'Investigating' | 'Mitigated' | 'Resolved') ?? 'Investigating');
    setAdrCode(drawer?.adrDetail?.code ?? 'ADR-014');
    setAdrTitle(drawer?.adrDetail?.title ?? '');
    setAdrStatus(drawer?.adrDetail?.status ?? 'Proposed');
    setAdrContext(drawer?.adrDetail?.context_md ?? '');
    setAdrDecision(drawer?.adrDetail?.decision_md ?? '');
    setAdrConseq(drawer?.adrDetail?.consequences_md ?? '');
    setInvName('');
    setInvEmail('');
    setInvRole('Engineer');
    setInvTempPw('');
    setIssuedTempPw(null);
    setCrName('');
    setCrDisplay('');
    setCrDesc('');
    setCrPerms(['N', 'S', 'R', 'N', 'S', 'N', 'N', 'R', 'R', 'N']);
    setTotpSetupInfo(null);
    setTotpTokenInput('');
    setTotpPassInput('');
  }, [drawer]);

  return (
    <aside className={`dw${drawer?.open ? ' open' : ''}`} aria-hidden={!drawer?.open}>
      {drawer && (
        <>
          <header>
            <h2>{drawer.title}</h2>
            <button type="button" className="ib" onClick={onClose} aria-label="Close drawer">
              ✕
            </button>
          </header>
          <div className="db">
            {drawer.type === 'form' ? (
              <form
                className="fm"
                onSubmit={(e) => {
                  e.preventDefault();
                  onCreateSubmit(drawer.formTitle ?? drawer.title, title, costCenter, amountOrDate);
                }}
              >
                <label>
                  Title
                  <input value={title} onChange={(e) => setTitle(e.target.value)} required />
                </label>
                <label>
                  Project / cost center
                  <select value={costCenter} onChange={(e) => setCostCenter(e.target.value)}>
                    <option value="VisionGate">VisionGate</option>
                    <option value="COXBIT Portal">COXBIT Portal</option>
                    <option value="Overhead">Overhead</option>
                  </select>
                </label>
                <label>
                  Amount / date
                  <input
                    type="text"
                    placeholder="₹ or date"
                    value={amountOrDate}
                    onChange={(e) => setAmountOrDate(e.target.value)}
                  />
                </label>
                <label>
                  Notes
                  <textarea
                    rows={3}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                  />
                </label>
                <div className="row">
                  <button type="submit" className="pb">
                    Create
                  </button>
                  <button type="button" className="sec" onClick={onClose}>
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <>
                {drawer.kv?.map((item) => (
                  <div className="kv" key={item.label}>
                    <span>{item.label}</span>
                    <b>
                      <Badge value={item.value} />
                    </b>
                  </div>
                ))}

                {(drawer.rowMode === 'audit' || (drawer.auditTrail && drawer.auditTrail.length > 0) || drawer.auditDetail) && (
                  <div className="df">
                    {drawer.auditDetail ? (
                      <div>
                        {`// ${drawer.auditDetail.timestamp} · ${drawer.auditDetail.actor_name} (${drawer.auditDetail.ip_address}) · ${drawer.auditDetail.module} · ${drawer.auditDetail.action}\n`}
                        {drawer.auditDetail.old_values && (
                          <span className="m">{`- ${JSON.stringify(drawer.auditDetail.old_values, null, 2)}\n`}</span>
                        )}
                        {drawer.auditDetail.new_values && (
                          <span className="p">{`+ ${JSON.stringify(drawer.auditDetail.new_values, null, 2)}\n`}</span>
                        )}
                        {!drawer.auditDetail.old_values && !drawer.auditDetail.new_values && (
                          <span>{`  entity: ${drawer.auditDetail.entity_type} (${drawer.auditDetail.entity_id})`}</span>
                        )}
                      </div>
                    ) : drawer.auditTrail && drawer.auditTrail.length > 0 ? (
                      drawer.auditTrail.map((entry, idx) => (
                        <div key={`${entry.action}-${idx}`} style={{ marginBottom: 6 }}>
                          {`// ${entry.time} · ${entry.actor} · ${entry.action}\n`}
                          {entry.old && (
                            <span className="m">{`- ${JSON.stringify(entry.old)}\n`}</span>
                          )}
                          {entry.new && (
                            <span className="p">{`+ ${JSON.stringify(entry.new)}\n`}</span>
                          )}
                        </div>
                      ))
                    ) : (
                      <>
                        {'// audit log\n'}
                        {`  "actor": "${drawer.auditActor ?? 'Founder'}"`}
                      </>
                    )}
                  </div>
                )}

                {localComments.length > 0 && (
                  <div style={{ marginTop: 14 }}>
                    <div style={{ fontSize: 12, color: 'var(--mu)', marginBottom: 6 }}>
                      Reviewer comments ({localComments.length})
                    </div>
                    {localComments.map((c, idx) => (
                      <div
                        key={`${c.actor}-${idx}`}
                        style={{
                          background: 'var(--sf2)',
                          borderRadius: 8,
                          padding: '8px 10px',
                          marginBottom: 6,
                          fontSize: 12.5,
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--mu)', fontSize: 11 }}>
                          <b>{c.actor}</b>
                          <span>{c.time}</span>
                        </div>
                        <div style={{ marginTop: 4 }}>{c.comment}</div>
                      </div>
                    ))}
                  </div>
                )}

                {commentOpen && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Add comment
                      <textarea
                        rows={2}
                        placeholder="Add review note or audit remark..."
                        value={commentText}
                        onChange={(e) => setCommentText(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const trimmed = commentText.trim();
                          if (!trimmed) return;
                          if (drawer.projectKind === 'task' && drawer.taskCode && onAddTaskComment) {
                            await onAddTaskComment(drawer.taskCode, trimmed);
                          } else if (drawer.entityId && onAddComment) {
                            await onAddComment(drawer.entityId, trimmed);
                          } else {
                            onToast('Comment noted');
                          }
                          setLocalComments((prev) => [
                            { actor: 'You', comment: trimmed, time: 'Just now' },
                            ...prev,
                          ]);
                          setCommentText('');
                          setCommentOpen(false);
                        }}
                      >
                        Post comment
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={() => setCommentOpen(false)}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}

                {escalateOpen && drawer.canEscalate && onEscalate && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Severity
                      <select
                        value={escalateSeverity}
                        onChange={(e) => setEscalateSeverity(e.target.value as 'Red' | 'Amber')}
                      >
                        <option value="Red">Red · Critical blocker</option>
                        <option value="Amber">Amber · Schedule risk</option>
                      </select>
                    </label>
                    <label>
                      Escalation note for Sprint &amp; Tech Lead
                      <textarea
                        rows={2}
                        placeholder="Describe blocker or action required..."
                        value={escalateNote}
                        onChange={(e) => setEscalateNote(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const trimmed = escalateNote.trim() || `Delivery escalation on ${drawer.title}`;
                          await onEscalate({
                            entity_type: drawer.escalationEntityType ?? 'milestone',
                            entity_title: drawer.title,
                            project_name: drawer.escalationProject ?? drawer.title,
                            note: trimmed,
                            severity: escalateSeverity,
                          });
                          setEscalateOpen(false);
                          onClose();
                        }}
                      >
                        Dispatch escalation
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={() => setEscalateOpen(false)}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}

                <div className="row">
                  {drawer.rowMode === 'appr' &&
                  drawer.tableId !== undefined &&
                  drawer.rowIndex !== undefined ? (
                    <>
                      <button
                        type="button"
                        className="pb"
                        onClick={() => {
                          onApproveAction(drawer.tableId!, drawer.rowIndex!, 'Approved');
                          onClose();
                        }}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={() => {
                          onApproveAction(drawer.tableId!, drawer.rowIndex!, 'Rejected');
                          onClose();
                        }}
                      >
                        Reject
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      className="pb"
                      onClick={() => {
                        onClose();
                        onToast('Saved');
                      }}
                    >
                      {drawer.type === 'row' ? 'Edit' : 'Save'}
                    </button>
                  )}
                  {drawer.canEscalate && onEscalate && (
                    <button
                      type="button"
                      className="sec"
                      onClick={() => setEscalateOpen((v) => !v)}
                    >
                      Escalate
                    </button>
                  )}
                  {drawer.financeKind === 'invoice' && drawer.entityId && (
                    <>
                      {onRecordPayment && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => setPayOpen((v) => !v)}
                        >
                          Record Payment
                        </button>
                      )}
                      {onCreditNote && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => setCnOpen((v) => !v)}
                        >
                          Credit Note
                        </button>
                      )}
                      {onDownloadDocument && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => onDownloadDocument('invoice', drawer.entityId)}
                        >
                          ⇩ GST Invoice
                        </button>
                      )}
                    </>
                  )}
                  {drawer.financeKind === 'payslip' && drawer.entityId && (
                    <>
                      {onDownloadDocument && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => onDownloadDocument('payslip', drawer.entityId)}
                        >
                          ⇩ Payslip
                        </button>
                      )}
                      {onRunPayroll && (
                        <button
                          type="button"
                          className="sec"
                          onClick={async () => {
                            await onRunPayroll('Dec 2026');
                            onClose();
                          }}
                        >
                          Run Payroll Batch
                        </button>
                      )}
                    </>
                  )}
                  {drawer.financeKind === 'export' && drawer.exportPackKey && onDownloadDocument && (
                    <button
                      type="button"
                      className="pb"
                      onClick={() => onDownloadDocument(drawer.exportPackKey!)}
                    >
                      ⇩ Download CA Pack
                    </button>
                  )}
                  {drawer.projectKind === 'milestone' && drawer.entityId && onSignoffMilestone && (
                    <button
                      type="button"
                      className="pb"
                      onClick={async () => {
                        await onSignoffMilestone(drawer.entityId!);
                        onClose();
                      }}
                    >
                      Sign Off → Draft Invoice
                    </button>
                  )}
                  {drawer.projectKind === 'cr' && drawer.entityId && onDecideCr && (
                    <>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          await onDecideCr(drawer.entityId!, 'Approved');
                          onClose();
                        }}
                      >
                        Approve CR
                      </button>
                      <button
                        type="button"
                        className="sec"
                        onClick={async () => {
                          await onDecideCr(drawer.entityId!, 'Rejected');
                          onClose();
                        }}
                      >
                        Reject CR
                      </button>
                    </>
                  )}
                  {drawer.projectKind === 'bug' && drawer.entityId && onUpdateBugStatus && (
                    <>
                      <button
                        type="button"
                        className="sec"
                        onClick={async () => {
                          await onUpdateBugStatus(drawer.entityId!, 'In Progress');
                          onClose();
                        }}
                      >
                        Start Triage
                      </button>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          await onUpdateBugStatus(drawer.entityId!, 'Done');
                          onClose();
                        }}
                      >
                        Mark Resolved
                      </button>
                    </>
                  )}
                  {drawer.projectKind === 'release' && drawer.entityId && onSignoffRelease && (
                    <button
                      type="button"
                      className="pb"
                      onClick={async () => {
                        await onSignoffRelease(drawer.entityId!, relSignoffNotes);
                        onClose();
                      }}
                    >
                      UAT Sign-Off → KB Changelog
                    </button>
                  )}
                  {drawer.internKind === 'cert' && drawer.certCode && onOpenVerifyCert && (
                    <button
                      type="button"
                      className="pb"
                      onClick={() => onOpenVerifyCert(drawer.certCode!)}
                    >
                      Open /verify/{drawer.certCode}
                    </button>
                  )}
                  <button
                    type="button"
                    className="sec"
                    onClick={() => setCommentOpen((v) => !v)}
                  >
                    Comment
                  </button>
                </div>

                {drawer.internKind === 'applicant' && drawer.entityId && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    {localScorecards.length > 0 && (
                      <div style={{ marginBottom: 12 }}>
                        <div style={{ fontSize: 12, color: 'var(--mu)', marginBottom: 6 }}>
                          Interview Scorecards ({localScorecards.length})
                        </div>
                        {localScorecards.map((sc) => (
                          <div
                            key={sc.id}
                            style={{ background: 'var(--sf2)', borderRadius: 8, padding: '8px 10px', marginBottom: 6, fontSize: 12 }}
                          >
                            <b>{sc.interviewer}</b> · {sc.recommendation} (Tech {sc.technical}, Prob {sc.problem_solving}, Comm {sc.communication})
                            {sc.notes && <div style={{ color: 'var(--mu)', marginTop: 3 }}>{sc.notes}</div>}
                          </div>
                        ))}
                      </div>
                    )}
                    <div style={{ fontSize: 12.5, fontWeight: 600, marginBottom: 8 }}>Submit Interview Scorecard</div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 6 }}>
                      <label>
                        Technical (1–5)
                        <input type="number" min={1} max={5} value={scTech} onChange={(e) => setScTech(Number(e.target.value))} />
                      </label>
                      <label>
                        Problem Solving
                        <input type="number" min={1} max={5} value={scProb} onChange={(e) => setScProb(Number(e.target.value))} />
                      </label>
                      <label>
                        Communication
                        <input type="number" min={1} max={5} value={scComm} onChange={(e) => setScComm(Number(e.target.value))} />
                      </label>
                    </div>
                    <label>
                      Recommendation
                      <select
                        value={scRec}
                        onChange={(e) => setScRec(e.target.value as 'Strong Hire' | 'Hire' | 'Hold' | 'No Hire')}
                      >
                        <option value="Strong Hire">Strong Hire</option>
                        <option value="Hire">Hire</option>
                        <option value="Hold">Hold</option>
                        <option value="No Hire">No Hire</option>
                      </select>
                    </label>
                    <label>
                      Interviewer Notes
                      <textarea rows={2} value={scNotes} onChange={(e) => setScNotes(e.target.value)} placeholder="Code quality & design evaluation..." />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      {onSubmitScorecard && (
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            await onSubmitScorecard(drawer.entityId!, {
                              technical_score: scTech,
                              problem_solving_score: scProb,
                              communication_score: scComm,
                              recommendation: scRec,
                              notes: scNotes,
                            });
                            setLocalScorecards((prev) => [
                              {
                                id: `${Date.now()}`,
                                interviewer: 'You',
                                technical: scTech,
                                problem_solving: scProb,
                                communication: scComm,
                                recommendation: scRec,
                                notes: scNotes,
                                time: 'Just now',
                              },
                              ...prev,
                            ]);
                            setScNotes('');
                          }}
                        >
                          Save Scorecard
                        </button>
                      )}
                      {onConvertApplicant && (
                        <button
                          type="button"
                          className="sec"
                          onClick={async () => {
                            await onConvertApplicant(drawer.entityId!);
                            onClose();
                          }}
                        >
                          Convert to Intern
                        </button>
                      )}
                    </div>
                  </div>
                )}

                {drawer.internKind === 'intern' && drawer.internDetail && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <div className="kv">
                      <span>Offer / NDA E-Sign</span>
                      <b>
                        {drawer.internDetail.offer_letter_signed && drawer.internDetail.nda_signed
                          ? 'Signed'
                          : 'Pending'}
                      </b>
                    </div>
                    <label style={{ marginTop: 10 }}>
                      GitHub Handle
                      <input
                        placeholder="@username"
                        value={ghHandle}
                        onChange={(e) => setGhHandle(e.target.value)}
                      />
                    </label>
                    <label style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 8 }}>
                      <input
                        type="checkbox"
                        checked={nocUploaded}
                        onChange={(e) => setNocUploaded(e.target.checked)}
                        style={{ width: 'auto', marginTop: 0 }}
                      />
                      College Bonafide / NOC Uploaded
                    </label>
                    <div className="row" style={{ marginTop: 10 }}>
                      {onSaveInternDocs && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => onSaveInternDocs(drawer.internDetail!.id, { github_handle: ghHandle, noc_uploaded: nocUploaded })}
                        >
                          Save Onboarding Docs
                        </button>
                      )}
                      {onEsignIntern && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => onEsignIntern(drawer.internDetail!.id)}
                        >
                          E-Sign Offer &amp; NDA
                        </button>
                      )}
                      {onActivateIntern && (
                        <button
                          type="button"
                          className="pb"
                          onClick={() => onActivateIntern(drawer.internDetail!.id)}
                        >
                          Activate Intern
                        </button>
                      )}
                    </div>
                    <div className="row" style={{ marginTop: 8 }}>
                      {onDownloadInternPdf && (
                        <>
                          <button
                            type="button"
                            className="sec"
                            onClick={() => onDownloadInternPdf(drawer.internDetail!.id, 'offer-nda-pdf')}
                          >
                            ⇩ Offer &amp; NDA PDF
                          </button>
                          <button
                            type="button"
                            className="sec"
                            onClick={() => onDownloadInternPdf(drawer.internDetail!.id, 'performance-report')}
                          >
                            ⇩ Performance Report PDF
                          </button>
                        </>
                      )}
                      {onSubmitReview && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => setRevOpen((v) => !v)}
                        >
                          Bi-Weekly Review
                        </button>
                      )}
                    </div>
                    {revOpen && onSubmitReview && (
                      <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--ln)' }}>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                          <label>
                            Code Quality (1–5)
                            <input type="number" min={1} max={5} value={revCq} onChange={(e) => setRevCq(Number(e.target.value))} />
                          </label>
                          <label>
                            Punctuality (1–5)
                            <input type="number" min={1} max={5} value={revPun} onChange={(e) => setRevPun(Number(e.target.value))} />
                          </label>
                          <label>
                            Problem Solving (1–5)
                            <input type="number" min={1} max={5} value={revPs} onChange={(e) => setRevPs(Number(e.target.value))} />
                          </label>
                          <label>
                            Ownership (1–5)
                            <input type="number" min={1} max={5} value={revOwn} onChange={(e) => setRevOwn(Number(e.target.value))} />
                          </label>
                        </div>
                        <label>
                          Mentor Feedback
                          <textarea rows={2} value={revNotes} onChange={(e) => setRevNotes(e.target.value)} />
                        </label>
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            await onSubmitReview({
                              intern_name: drawer.internDetail!.full_name,
                              code_quality: revCq,
                              punctuality: revPun,
                              problem_solving: revPs,
                              ownership: revOwn,
                              notes: revNotes,
                            });
                            setRevOpen(false);
                          }}
                        >
                          Submit Rubric Evaluation
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {drawer.hrmsKind === 'employee360' && drawer.employee360 && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <div className="kv">
                      <span>KYC Vault Status</span>
                      <b>{drawer.employee360.has_kyc_vault ? 'Verified & Encrypted' : 'Pending KYC'}</b>
                    </div>
                    {drawer.employee360.compensation_history.length > 0 && (
                      <div style={{ marginTop: 10 }}>
                        <small style={{ color: 'var(--mu)', fontWeight: 600 }}>Compensation History</small>
                        <div style={{ marginTop: 4, display: 'grid', gap: 4 }}>
                          {drawer.employee360.compensation_history.map((c) => (
                            <div key={`${c.date}-${c.ctc}`} className="kv" style={{ fontSize: 12 }}>
                              <span>{c.date} · {c.note}</span>
                              <b>{c.ctc}</b>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    <div className="row" style={{ marginTop: 10 }}>
                      {onUpdateEmployeeKyc && (
                        <button
                          type="button"
                          className="sec"
                          onClick={() => setKycOpen((v) => !v)}
                        >
                          {kycOpen ? 'Hide KYC / Bank Form' : 'Edit KYC & Bank Vault'}
                        </button>
                      )}
                      {onDownloadRelievingPdf && (
                        <button
                          type="button"
                          className="pb"
                          onClick={() => onDownloadRelievingPdf(drawer.employee360!.full_name)}
                        >
                          ⇩ Relieving Letter PDF
                        </button>
                      )}
                    </div>
                    {kycOpen && onUpdateEmployeeKyc && (
                      <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--ln)' }}>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                          <label>
                            Department
                            <input value={kycDept} onChange={(e) => setKycDept(e.target.value)} />
                          </label>
                          <label>
                            Phone
                            <input value={kycPhone} onChange={(e) => setKycPhone(e.target.value)} />
                          </label>
                          <label>
                            PAN Number (Encrypted)
                            <input
                              placeholder="ABCDE1234F"
                              value={kycPan}
                              onChange={(e) => setKycPan(e.target.value.toUpperCase())}
                            />
                          </label>
                          <label>
                            Aadhaar Number (Encrypted)
                            <input
                              placeholder="12-digit Aadhaar"
                              value={kycAadhaar}
                              onChange={(e) => setKycAadhaar(e.target.value)}
                            />
                          </label>
                          <label>
                            Bank Account Number
                            <input
                              placeholder="Account number"
                              value={kycBank}
                              onChange={(e) => setKycBank(e.target.value)}
                            />
                          </label>
                          <label>
                            IFSC Code
                            <input
                              placeholder="HDFC0001234"
                              value={kycIfsc}
                              onChange={(e) => setKycIfsc(e.target.value.toUpperCase())}
                            />
                          </label>
                        </div>
                        <label style={{ marginTop: 6 }}>
                          Emergency Contact
                          <input value={kycEmergency} onChange={(e) => setKycEmergency(e.target.value)} />
                        </label>
                        <button
                          type="button"
                          className="pb"
                          style={{ marginTop: 8 }}
                          onClick={async () => {
                            await onUpdateEmployeeKyc(drawer.employee360!.id, {
                              department: kycDept || undefined,
                              phone: kycPhone || undefined,
                              emergency_contact: kycEmergency || undefined,
                              pan_number: kycPan.trim() || undefined,
                              aadhaar_number: kycAadhaar.trim() || undefined,
                              bank_account_number: kycBank.trim() || undefined,
                              ifsc_code: kycIfsc.trim() || undefined,
                            });
                            setKycOpen(false);
                          }}
                        >
                          Save Encrypted KYC &amp; Bank
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {drawer.hrmsKind === 'appraisal' && onSubmitAppraisal && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <small style={{ color: 'var(--mu)', fontWeight: 600 }}>
                      Appraisal Split-Pane Review ({drawer.appraisalDetail?.period_label ?? 'H2 2026'})
                    </small>
                    <div
                      style={{
                        display: 'grid',
                        gridTemplateColumns: '1fr 1fr',
                        gap: 10,
                        marginTop: 8,
                        padding: 10,
                        border: '1px solid var(--ln)',
                        borderRadius: 8,
                      }}
                    >
                      <div>
                        <b style={{ fontSize: 12 }}>Self Assessment</b>
                        <label style={{ marginTop: 6 }}>
                          Self Rating (1–5)
                          <input
                            type="number"
                            min={1}
                            max={5}
                            value={appSelfRating}
                            onChange={(e) => setAppSelfRating(Number(e.target.value))}
                          />
                        </label>
                        <label>
                          Self Notes
                          <textarea
                            rows={3}
                            value={appSelfNotes}
                            onChange={(e) => setAppSelfNotes(e.target.value)}
                          />
                        </label>
                      </div>
                      <div>
                        <b style={{ fontSize: 12 }}>Manager Assessment</b>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6, marginTop: 6 }}>
                          <label>
                            Rating (1–5)
                            <input
                              type="number"
                              min={1}
                              max={5}
                              placeholder="1-5"
                              value={appMgrRating}
                              onChange={(e) => setAppMgrRating(e.target.value)}
                            />
                          </label>
                          <label>
                            Increment %
                            <input
                              type="number"
                              min={0}
                              max={100}
                              value={appIncrement}
                              onChange={(e) => setAppIncrement(e.target.value)}
                            />
                          </label>
                        </div>
                        <label>
                          Manager Notes
                          <textarea
                            rows={3}
                            value={appMgrNotes}
                            onChange={(e) => setAppMgrNotes(e.target.value)}
                          />
                        </label>
                      </div>
                    </div>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 10 }}
                      onClick={async () => {
                        await onSubmitAppraisal({
                          employee_name: drawer.appraisalDetail?.employee_name ?? drawer.title,
                          period_label: drawer.appraisalDetail?.period_label ?? 'H2 2026',
                          self_rating: appSelfRating,
                          self_notes: appSelfNotes.trim() || 'Self review submitted.',
                          manager_rating: appMgrRating.trim() ? Number(appMgrRating) : null,
                          manager_notes: appMgrNotes.trim(),
                          increment_pct: Number(appIncrement) || 0,
                        });
                        onClose();
                      }}
                    >
                      Save Appraisal Review
                    </button>
                  </div>
                )}

                {drawer.crmKind === 'client360' && drawer.client360 && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <div className="kv" style={{ alignItems: 'center' }}>
                      <span>External Client Portal</span>
                      <div style={{ display: 'flex', gap: 6 }}>
                        {onOpenPortalToken && (
                          <button
                            type="button"
                            className="pb"
                            style={{ fontSize: 12, padding: '4px 10px' }}
                            onClick={() => onOpenPortalToken(drawer.client360!.portal_path)}
                          >
                            Open /portal/:token ↗
                          </button>
                        )}
                        {onGeneratePortalLink && (
                          <button
                            type="button"
                            className="sec"
                            style={{ fontSize: 12, padding: '4px 10px' }}
                            onClick={async () => {
                              await onGeneratePortalLink(drawer.client360!.name);
                            }}
                          >
                            Copy Magic Link
                          </button>
                        )}
                      </div>
                    </div>

                    <div style={{ marginTop: 12 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <small style={{ color: 'var(--mu)', fontWeight: 600 }}>
                          Contacts ({drawer.client360.contacts.length})
                        </small>
                        {onAddAccountContact && (
                          <button
                            type="button"
                            className="sec"
                            style={{ fontSize: 11, padding: '2px 8px' }}
                            onClick={() => setCtOpen((v) => !v)}
                          >
                            {ctOpen ? 'Cancel' : '+ Add Contact'}
                          </button>
                        )}
                      </div>
                      <div style={{ marginTop: 6, display: 'grid', gap: 4 }}>
                        {drawer.client360.contacts.map((ct) => (
                          <div key={ct.id} className="kv" style={{ fontSize: 12 }}>
                            <span>
                              <b>{ct.full_name}</b> · {ct.designation || 'Contact'}
                            </span>
                            <small>{ct.email || ct.phone || '—'}</small>
                          </div>
                        ))}
                        {drawer.client360.contacts.length === 0 && (
                          <div style={{ fontSize: 12, color: 'var(--mu)' }}>No contacts linked yet.</div>
                        )}
                      </div>
                      {ctOpen && onAddAccountContact && (
                        <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid var(--ln)' }}>
                          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                            <input placeholder="Full Name" value={ctName} onChange={(e) => setCtName(e.target.value)} />
                            <input placeholder="Designation" value={ctRole} onChange={(e) => setCtRole(e.target.value)} />
                            <input placeholder="Email" value={ctEmail} onChange={(e) => setCtEmail(e.target.value)} />
                            <input placeholder="Phone" value={ctPhone} onChange={(e) => setCtPhone(e.target.value)} />
                          </div>
                          <button
                            type="button"
                            className="pb"
                            style={{ marginTop: 6 }}
                            onClick={async () => {
                              if (!ctName.trim()) return;
                              await onAddAccountContact(drawer.client360!.id, {
                                full_name: ctName.trim(),
                                designation: ctRole.trim(),
                                email: ctEmail.trim(),
                                phone: ctPhone.trim(),
                              });
                              setCtOpen(false);
                              onClose();
                            }}
                          >
                            Save Contact
                          </button>
                        </div>
                      )}
                    </div>

                    {drawer.client360.deals.length > 0 && (
                      <div style={{ marginTop: 12 }}>
                        <small style={{ color: 'var(--mu)', fontWeight: 600 }}>Active Deals &amp; Pipeline</small>
                        <div style={{ marginTop: 4, display: 'grid', gap: 4 }}>
                          {drawer.client360.deals.map((d) => (
                            <div key={d.id} className="kv" style={{ fontSize: 12 }}>
                              <span>{d.title} ({d.stage})</span>
                              <b>{d.probability_pct}%</b>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {drawer.client360.contracts.length > 0 && (
                      <div style={{ marginTop: 12 }}>
                        <small style={{ color: 'var(--mu)', fontWeight: 600 }}>Contracts &amp; AMCs</small>
                        <div style={{ marginTop: 4, display: 'grid', gap: 4 }}>
                          {drawer.client360.contracts.map((c) => (
                            <div key={c.id} className="kv" style={{ fontSize: 12 }}>
                              <span>{c.document_name} ({c.contract_type})</span>
                              <Badge value={c.status} />
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {drawer.crmKind === 'deal' && drawer.dealDetail && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <label>
                      Win Probability ({dealProb}%)
                      <input
                        type="range"
                        min={0}
                        max={100}
                        step={5}
                        value={dealProb}
                        style={{ width: '100%', accentColor: 'var(--ac)' }}
                        onChange={(e) => setDealProb(Number(e.target.value))}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      {onUpdateDealProb && (
                        <button
                          type="button"
                          className="sec"
                          onClick={async () => {
                            await onUpdateDealProb(drawer.dealDetail!.id, dealProb);
                            onClose();
                          }}
                        >
                          Save Probability ({dealProb}%)
                        </button>
                      )}
                      {onMarkDealWon && drawer.dealDetail.stage !== 'Won' && (
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            await onMarkDealWon(drawer.dealDetail!.id);
                            onClose();
                          }}
                        >
                          Mark Won → Provision Project
                        </button>
                      )}
                    </div>
                  </div>
                )}

                {drawer.crmKind === 'quote' && drawer.entityId && onDownloadQuotationPdf && (
                  <div className="row" style={{ marginTop: 14 }}>
                    <button
                      type="button"
                      className="pb"
                      onClick={() => onDownloadQuotationPdf(drawer.entityId!)}
                    >
                      ⇩ Commercial Quotation PDF
                    </button>
                  </div>
                )}

                {drawer.crmKind === 'csvImport' && onImportLeadsCsv && (
                  <div className="fm" style={{ marginTop: 10 }}>
                    <label>
                      Lead Source Format
                      <select
                        value={csvSource}
                        onChange={(e) => setCsvSource(e.target.value as 'Auto' | 'LinkedIn' | 'Apollo' | 'Crunchbase')}
                      >
                        <option value="Auto">Auto-Detect CSV</option>
                        <option value="LinkedIn">LinkedIn Sales Navigator</option>
                        <option value="Apollo">Apollo.io Export</option>
                        <option value="Crunchbase">Crunchbase Organization CSV</option>
                      </select>
                    </label>
                    <label>
                      Paste CSV Content (with Header Row)
                      <textarea
                        rows={6}
                        value={csvText}
                        onChange={(e) => setCsvText(e.target.value)}
                      />
                    </label>
                    <label>
                      Or Upload `.csv` File
                      <input
                        type="file"
                        accept=".csv,text/csv"
                        onChange={async (e) => {
                          const f = e.target.files?.[0];
                          if (!f) return;
                          setCsvText(await f.text());
                        }}
                      />
                    </label>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 8 }}
                      onClick={async () => {
                        await onImportLeadsCsv({ csv_text: csvText, source: csvSource });
                        onClose();
                      }}
                    >
                      Import Leads into Pipeline
                    </button>
                  </div>
                )}

                {drawer.compKind === 'obligation' && drawer.obligationDetail && onUpdateObligation && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <small style={{ color: 'var(--mu)', fontWeight: 600 }}>
                      Update Statutory SRN / ARN &amp; Filing Status ({drawer.obligationDetail.category})
                    </small>
                    <label style={{ marginTop: 8 }}>
                      Filing Status
                      <select value={obStatus} onChange={(e) => setObStatus(e.target.value)}>
                        <option value="Upcoming">Upcoming</option>
                        <option value="In Progress">In Progress</option>
                        <option value="Filed">Filed</option>
                        <option value="Paid">Paid</option>
                      </select>
                    </label>
                    <label>
                      MCA SRN / GST ARN Reference
                      <input
                        placeholder="e.g. SRN AA9012456 or ARN AA3312098"
                        value={obSrn}
                        onChange={(e) => setObSrn(e.target.value)}
                      />
                    </label>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 8 }}
                      onClick={async () => {
                        await onUpdateObligation(drawer.obligationDetail!.id, {
                          status: obStatus,
                          srn_arn: obSrn.trim() || undefined,
                        });
                        onClose();
                      }}
                    >
                      Save Statutory Filing
                    </button>
                  </div>
                )}

                {drawer.compKind === 'tranche' && drawer.trancheDetail && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <small style={{ color: 'var(--mu)', fontWeight: 600 }}>
                      Tranche Missing-Artifact Gate &amp; Speed Post Dispatch
                    </small>
                    <div style={{ marginTop: 8, display: 'grid', gap: 6 }}>
                      <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <input type="checkbox" checked={trUc} onChange={(e) => setTrUc(e.target.checked)} style={{ width: 'auto', marginTop: 0 }} />
                        Utilization Certificate (UC) Uploaded
                      </label>
                      <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <input type="checkbox" checked={trSoe} onChange={(e) => setTrSoe(e.target.checked)} style={{ width: 'auto', marginTop: 0 }} />
                        Statement of Expenditure (SoE) Uploaded
                      </label>
                      <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <input type="checkbox" checked={trAud} onChange={(e) => setTrAud(e.target.checked)} style={{ width: 'auto', marginTop: 0 }} />
                        CA Audit Report Uploaded
                      </label>
                    </div>
                    <label style={{ marginTop: 8 }}>
                      Speed Post / Courier Tracking ID
                      <input
                        placeholder="e.g. EE123499001IN"
                        value={trTrack}
                        onChange={(e) => setTrTrack(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 10 }}>
                      {onSaveTrancheArtifacts && (
                        <button
                          type="button"
                          className="sec"
                          onClick={async () => {
                            await onSaveTrancheArtifacts(drawer.trancheDetail!.id, {
                              uc_uploaded: trUc,
                              soe_uploaded: trSoe,
                              audit_report_uploaded: trAud,
                            });
                          }}
                        >
                          Save Artifact Flags
                        </button>
                      )}
                      {onDispatchTranche && (
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            await onDispatchTranche(drawer.trancheDetail!.id, {
                              tracking_id: trTrack.trim() || 'EE000011223IN',
                              status: 'In Progress',
                              uc_uploaded: trUc,
                              soe_uploaded: trSoe,
                              audit_report_uploaded: trAud,
                            });
                            onClose();
                          }}
                        >
                          Submit &amp; Dispatch Tranche
                        </button>
                      )}
                    </div>
                  </div>
                )}

                {drawer.compKind === 'vault' && drawer.vaultDetail && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <label>
                      Watermark Recipient Label
                      <input value={vaultRecipient} onChange={(e) => setVaultRecipient(e.target.value)} />
                    </label>
                    <div style={{ marginTop: 10 }}>
                      <small style={{ color: 'var(--mu)', fontWeight: 600 }}>
                        Encrypted Vault Objects ({drawer.vaultDetail.files.length})
                      </small>
                      <div style={{ marginTop: 6, display: 'grid', gap: 6 }}>
                        {drawer.vaultDetail.files.map((vf) => (
                          <div key={vf.id} className="kv" style={{ fontSize: 12, alignItems: 'center' }}>
                            <span>
                              <b>{vf.filename}</b> · {vf.byte_size}B
                            </span>
                            {onGenerateVaultShare && (
                              <button
                                type="button"
                                className="sec"
                                style={{ fontSize: 11, padding: '3px 8px' }}
                                onClick={() => onGenerateVaultShare(drawer.vaultDetail!.id, vf.id, vaultRecipient)}
                              >
                                ⇩ Watermarked Link
                              </button>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                    {onUploadVaultFile && (
                      <label style={{ marginTop: 12 }}>
                        Upload New Document (AES/OCI-S3 Encrypted at Rest)
                        <input
                          type="file"
                          onChange={async (e) => {
                            const f = e.target.files?.[0];
                            if (!f) return;
                            const buf = await f.arrayBuffer();
                            const bytes = new Uint8Array(buf);
                            let bin = '';
                            for (let k = 0; k < bytes.length; k += 1) bin += String.fromCharCode(bytes[k]);
                            const b64 = btoa(bin);
                            await onUploadVaultFile(drawer.vaultDetail!.id, {
                              filename: f.name,
                              content_base64: b64,
                              content_type: f.type || 'application/octet-stream',
                            });
                            onClose();
                          }}
                        />
                      </label>
                    )}
                    {onGenerateVaultShare && (
                      <button
                        type="button"
                        className="pb"
                        style={{ marginTop: 10 }}
                        onClick={() => onGenerateVaultShare(drawer.vaultDetail!.id, undefined, vaultRecipient)}
                      >
                        Generate 15-Min Watermarked Folder Share Link
                      </button>
                    )}
                  </div>
                )}

                {drawer.compKind === 'newGrant' && onCreateGrant && (
                  <div className="fm" style={{ marginTop: 10 }}>
                    <label>
                      Grant Scheme Name
                      <input
                        placeholder="e.g. DST NIDHI Prayas"
                        value={grantName}
                        onChange={(e) => setGrantName(e.target.value)}
                      />
                    </label>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                      <label>
                        Scheme Code
                        <input value={grantCode} onChange={(e) => setGrantCode(e.target.value)} />
                      </label>
                      <label>
                        Sanctioned Amount (₹)
                        <input type="number" value={grantAmt} onChange={(e) => setGrantAmt(e.target.value)} />
                      </label>
                    </div>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 10 }}
                      onClick={async () => {
                        if (!grantName.trim()) return;
                        await onCreateGrant({
                          name: grantName.trim(),
                          scheme_code: grantCode.trim() || 'GRANT',
                          sanctioned_amount: Number(grantAmt) || 1000000,
                        });
                        onClose();
                      }}
                    >
                      Register Grant Scheme
                    </button>
                  </div>
                )}

                {drawer.compKind === 'newPartner' && onCreatePartner && (
                  <div className="fm" style={{ marginTop: 10 }}>
                    <label>
                      Partner Institution Name
                      <input placeholder="e.g. IIT Madras HTIC" value={kpName} onChange={(e) => setKpName(e.target.value)} />
                    </label>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                      <label>
                        Partner Type
                        <select value={kpType} onChange={(e) => setKpType(e.target.value)}>
                          <option value="College">College</option>
                          <option value="Incubator">Incubator</option>
                          <option value="Research lab">Research lab</option>
                        </select>
                      </label>
                      <label>
                        MoU Validity
                        <input value={kpValid} onChange={(e) => setKpValid(e.target.value)} />
                      </label>
                    </div>
                    <label>
                      Contact Person
                      <input placeholder="Dean / Nodal Officer" value={kpContact} onChange={(e) => setKpContact(e.target.value)} />
                    </label>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                      <label>
                        Bank Account Number
                        <input placeholder="1234567890" value={kpBank} onChange={(e) => setKpBank(e.target.value)} />
                      </label>
                      <label>
                        IFSC Code
                        <input placeholder="SBIN0004123" value={kpIfsc} onChange={(e) => setKpIfsc(e.target.value.toUpperCase())} />
                      </label>
                    </div>
                    <label>
                      Cancelled Cheque Reference / File Key
                      <input placeholder="cheque_scan_01.pdf" value={kpChequeRef} onChange={(e) => setKpChequeRef(e.target.value)} />
                    </label>
                    <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <input type="checkbox" checked={kpChequeUp} onChange={(e) => setKpChequeUp(e.target.checked)} style={{ width: 'auto', marginTop: 0 }} />
                      Cancelled Cheque Uploaded &amp; Verified
                    </label>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 8 }}
                      onClick={async () => {
                        if (!kpName.trim() || !kpContact.trim()) return;
                        await onCreatePartner({
                          partner_name: kpName.trim(),
                          partner_type: kpType,
                          contact_person: kpContact.trim(),
                          validity: kpValid.trim() || 'Jun 2028',
                          bank_account_number: kpBank.trim(),
                          ifsc_code: kpIfsc.trim(),
                          cancelled_cheque_uploaded: kpChequeUp,
                          cancelled_cheque_ref: kpChequeRef.trim(),
                        });
                        onClose();
                      }}
                    >
                      Save Knowledge Partner &amp; Bank KYC
                    </button>
                  </div>
                )}

                {drawer.infraKind === 'asset' && drawer.assetDetail && (
                  <div className="fm" style={{ marginTop: 14 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                      <small style={{ color: 'var(--mu)', fontWeight: 600 }}>
                        Custody History ({drawer.assetDetail.assignments.length})
                      </small>
                      {onDownloadAssetHandoverPdf && (
                        <button
                          type="button"
                          className="pb"
                          style={{ fontSize: 12, padding: '4px 10px' }}
                          onClick={() => onDownloadAssetHandoverPdf(drawer.assetDetail!.id)}
                        >
                          ⇩ Asset Handover PDF
                        </button>
                      )}
                    </div>
                    <div style={{ display: 'grid', gap: 4, marginBottom: 10 }}>
                      {drawer.assetDetail.assignments.map((aa) => (
                        <div key={aa.id} className="kv" style={{ fontSize: 12 }}>
                          <span>
                            <b>{aa.holder_name}</b> · {aa.condition_notes}
                          </span>
                          <Badge value={aa.status} />
                        </div>
                      ))}
                    </div>
                    {onAssignAsset && (
                      <>
                        <label>
                          Assign To Employee / Intern
                          <input
                            placeholder="e.g. Divya S"
                            value={assetHolder}
                            onChange={(e) => setAssetHolder(e.target.value)}
                          />
                        </label>
                        <label>
                          Condition &amp; Accessories
                          <input value={assetNotes} onChange={(e) => setAssetNotes(e.target.value)} />
                        </label>
                        <div className="row" style={{ marginTop: 8 }}>
                          <button
                            type="button"
                            className="pb"
                            onClick={async () => {
                              if (!assetHolder.trim()) return;
                              await onAssignAsset(drawer.assetDetail!.id, {
                                holder_name: assetHolder.trim(),
                                condition_notes: assetNotes.trim(),
                              });
                              onClose();
                            }}
                          >
                            Assign Asset Custody
                          </button>
                          {onReturnAsset && drawer.assetDetail.status === 'Active' && (
                            <button
                              type="button"
                              className="sec"
                              onClick={async () => {
                                await onReturnAsset(drawer.assetDetail!.id);
                                onClose();
                              }}
                            >
                              Mark Returned to IT
                            </button>
                          )}
                        </div>
                      </>
                    )}
                  </div>
                )}

                {(drawer.infraKind === 'incident' || drawer.infraKind === 'newIncident') && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                      <label>
                        Service Name
                        <input
                          value={incService}
                          disabled={drawer.infraKind === 'incident'}
                          onChange={(e) => setIncService(e.target.value)}
                        />
                      </label>
                      <label>
                        Severity
                        <select value={incSeverity} onChange={(e) => setIncSeverity(e.target.value as 'Critical' | 'High' | 'Medium' | 'Low')}>
                          <option value="Critical">Critical</option>
                          <option value="High">High</option>
                          <option value="Medium">Medium</option>
                          <option value="Low">Low</option>
                        </select>
                      </label>
                      <label>
                        MTTR Duration
                        <input value={incMttr} onChange={(e) => setIncMttr(e.target.value)} />
                      </label>
                      <label>
                        Status
                        <select value={incStatus} onChange={(e) => setIncStatus(e.target.value as 'Investigating' | 'Mitigated' | 'Resolved')}>
                          <option value="Investigating">Investigating</option>
                          <option value="Mitigated">Mitigated</option>
                          <option value="Resolved">Resolved</option>
                        </select>
                      </label>
                    </div>
                    <label>
                      Root Cause
                      <input value={incRoot} placeholder="Summary root cause..." onChange={(e) => setIncRoot(e.target.value)} />
                    </label>
                    <label>
                      Incident Timeline Notes
                      <textarea rows={2} value={incTimeline} onChange={(e) => setIncTimeline(e.target.value)} />
                    </label>
                    <label>
                      Preventive Action Items
                      <textarea rows={2} value={incActions} onChange={(e) => setIncActions(e.target.value)} />
                    </label>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 8 }}
                      onClick={async () => {
                        if (drawer.infraKind === 'newIncident' && onCreateIncident) {
                          await onCreateIncident({
                            service_name: incService.trim() || 'peoplesync.in',
                            severity: incSeverity,
                            mttr_label: incMttr.trim() || 'In Progress',
                            root_cause: incRoot.trim() || 'Investigating service degradation',
                            timeline_notes: incTimeline.trim(),
                            action_items: incActions.trim(),
                            status: incStatus,
                          });
                        } else if (drawer.infraKind === 'incident' && drawer.incidentDetail && onUpdateIncident) {
                          await onUpdateIncident(drawer.incidentDetail.id, {
                            severity: incSeverity,
                            mttr_label: incMttr.trim(),
                            root_cause: incRoot.trim(),
                            timeline_notes: incTimeline.trim(),
                            action_items: incActions.trim(),
                            status: incStatus,
                          });
                        }
                        onClose();
                      }}
                    >
                      {drawer.infraKind === 'newIncident' ? 'Create Post-Mortem Record' : 'Update Post-Mortem'}
                    </button>
                  </div>
                )}

                {drawer.infraKind === 'secret' && drawer.entityId && onRotateSecret && (
                  <div className="row" style={{ marginTop: 14 }}>
                    <button
                      type="button"
                      className="pb"
                      onClick={async () => {
                        await onRotateSecret(drawer.entityId!);
                        onClose();
                      }}
                    >
                      ⟳ Confirm Key Rotation (Reset 90-Day Clock)
                    </button>
                  </div>
                )}

                {(drawer.kbKind === 'adr' || drawer.kbKind === 'newAdr') && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                      <label>
                        ADR Code
                        <input value={adrCode} disabled={drawer.kbKind === 'adr'} onChange={(e) => setAdrCode(e.target.value.toUpperCase())} />
                      </label>
                      <label>
                        Decision Status
                        <select value={adrStatus} onChange={(e) => setAdrStatus(e.target.value)}>
                          <option value="Proposed">Proposed</option>
                          <option value="Accepted">Accepted</option>
                          <option value="Deprecated">Deprecated</option>
                          <option value="Superseded">Superseded</option>
                        </select>
                      </label>
                    </div>
                    <label>
                      Decision Title
                      <input value={adrTitle} onChange={(e) => setAdrTitle(e.target.value)} />
                    </label>
                    <label>
                      Context (Markdown)
                      <textarea rows={2} value={adrContext} onChange={(e) => setAdrContext(e.target.value)} />
                    </label>
                    <label>
                      Decision (Markdown)
                      <textarea rows={2} value={adrDecision} onChange={(e) => setAdrDecision(e.target.value)} />
                    </label>
                    <label>
                      Consequences (Markdown)
                      <textarea rows={2} value={adrConseq} onChange={(e) => setAdrConseq(e.target.value)} />
                    </label>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 8 }}
                      onClick={async () => {
                        if (drawer.kbKind === 'newAdr' && onCreateAdr) {
                          await onCreateAdr({
                            code: adrCode.trim() || 'ADR-014',
                            title: adrTitle.trim() || 'Architecture Decision',
                            status: adrStatus,
                            date_label: 'Dec 12',
                            author: 'Karthik R',
                            context_md: adrContext,
                            decision_md: adrDecision,
                            consequences_md: adrConseq,
                          });
                        } else if (drawer.kbKind === 'adr' && drawer.adrDetail && onUpdateAdr) {
                          await onUpdateAdr(drawer.adrDetail.id, {
                            title: adrTitle.trim(),
                            status: adrStatus,
                            context_md: adrContext,
                            decision_md: adrDecision,
                            consequences_md: adrConseq,
                          });
                        }
                        onClose();
                      }}
                    >
                      {drawer.kbKind === 'newAdr' ? 'Publish ADR Record' : 'Update ADR Record'}
                    </button>
                  </div>
                )}

                {drawer.adminKind === 'invite' && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Full Name
                      <input value={invName} placeholder="e.g., Sneha Verma" onChange={(e) => setInvName(e.target.value)} />
                    </label>
                    <label>
                      Work Email
                      <input value={invEmail} placeholder="sneha@nuvam.in" onChange={(e) => setInvEmail(e.target.value)} />
                    </label>
                    <label>
                      Role Assignment
                      <input value={invRole} placeholder="Engineer / Operations / CustomRole" onChange={(e) => setInvRole(e.target.value)} />
                    </label>
                    <label>
                      Temporary Password (optional — auto-generated if blank)
                      <input value={invTempPw} placeholder="Auto-generate strong password" onChange={(e) => setInvTempPw(e.target.value)} />
                    </label>
                    {issuedTempPw && (
                      <div className="al ok" style={{ marginTop: 8 }}>
                        Temp Password Issued: <code>{issuedTempPw}</code>
                      </div>
                    )}
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 10 }}
                      onClick={async () => {
                        if (!onInviteUser || !invEmail.trim() || !invName.trim()) return;
                        const res = await onInviteUser({
                          full_name: invName.trim(),
                          email: invEmail.trim(),
                          role_name: invRole.trim() || 'Engineer',
                          temporary_password: invTempPw.trim() || undefined,
                        });
                        if (res && res.temporary_password) {
                          setIssuedTempPw(res.temporary_password);
                        }
                      }}
                    >
                      Send User Invite &amp; Issue Credentials
                    </button>
                  </div>
                )}

                {drawer.adminKind === 'user' && drawer.adminUser && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <div style={{ fontSize: 12.5, color: 'var(--mu)', marginBottom: 8 }}>
                      Account ID: <code>{drawer.adminUser.id}</code> · {drawer.adminUser.email}
                    </div>
                    {issuedTempPw && (
                      <div className="al ok" style={{ marginBottom: 10 }}>
                        New Temporary Password: <code>{issuedTempPw}</code>
                      </div>
                    )}
                    <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
                      {onForceResetPassword && (
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            const res = await onForceResetPassword(drawer.adminUser!.id);
                            if (res && res.temporary_password) setIssuedTempPw(res.temporary_password);
                          }}
                        >
                          Force-Reset Password
                        </button>
                      )}
                      {onKillUserSessions && (
                        <button
                          type="button"
                          className="sec"
                          style={{ color: 'var(--bd)' }}
                          onClick={async () => {
                            await onKillUserSessions(drawer.adminUser!.id);
                          }}
                        >
                          Kill All Sessions
                        </button>
                      )}
                    </div>
                    {onUpdateUserStatus && (
                      <div className="row" style={{ marginTop: 10, gap: 6 }}>
                        {(['Active', 'Suspended', 'Offboarded'] as const).map((st) => (
                          <button
                            key={st}
                            type="button"
                            className={`chip${drawer.adminUser!.status === st ? ' on' : ''}`}
                            onClick={async () => {
                              await onUpdateUserStatus(drawer.adminUser!.id, st);
                            }}
                          >
                            Set {st}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {drawer.adminKind === 'sessions' && (
                  <div style={{ marginTop: 12 }}>
                    <div style={{ fontSize: 12.5, color: 'var(--mu)', marginBottom: 8 }}>
                      Active &amp; recent JWT/Refresh token sessions stored in <code>core_iam.user_sessions</code>
                    </div>
                    {(drawer.adminSessions ?? []).map((s) => (
                      <div
                        key={s.id}
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          padding: '8px 10px',
                          border: '1px solid var(--ln)',
                          borderRadius: 8,
                          marginBottom: 6,
                          fontSize: 12,
                        }}
                      >
                        <div>
                          <b>{s.full_name}</b> ({s.role_name})<br />
                          <span style={{ color: 'var(--mu)' }}>
                            {s.ip_address} · {s.created_at}
                          </span>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <Badge value={s.revoked ? 'Revoked' : 'Active'} />
                          {!s.revoked && onRevokeSession && (
                            <button
                              type="button"
                              className="sec"
                              style={{ padding: '3px 8px', fontSize: 11, color: 'var(--bd)' }}
                              onClick={async () => {
                                await onRevokeSession(s.id);
                              }}
                            >
                              Revoke
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                    {(drawer.adminSessions ?? []).length === 0 && (
                      <div style={{ color: 'var(--mu)', fontSize: 12.5 }}>No tracked sessions yet.</div>
                    )}
                  </div>
                )}

                {drawer.adminKind === 'customRole' && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                      <label>
                        Role Key (e.g., QA Lead)
                        <input value={crName} placeholder="QA Lead" onChange={(e) => setCrName(e.target.value)} />
                      </label>
                      <label>
                        Display Label
                        <input value={crDisplay} placeholder="QA & Release Lead" onChange={(e) => setCrDisplay(e.target.value)} />
                      </label>
                    </div>
                    <label>
                      Scope Description
                      <input value={crDesc} placeholder="Scoped access to Projects, KB, and IT" onChange={(e) => setCrDesc(e.target.value)} />
                    </label>
                    <div style={{ marginTop: 8, fontSize: 12, fontWeight: 600 }}>Module Permissions (1–10)</div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6, marginTop: 6 }}>
                      {RBAC_MODULES.map((mName, idx) => (
                        <label key={mName} style={{ fontSize: 11.5 }}>
                          {idx + 1}. {mName}
                          <select
                            value={crPerms[idx]}
                            onChange={(e) => {
                              const next = [...crPerms];
                              next[idx] = e.target.value as AccessLevel;
                              setCrPerms(next);
                            }}
                          >
                            <option value="F">Full (F)</option>
                            <option value="W">Write (W)</option>
                            <option value="R">Read (R)</option>
                            <option value="S">Self (S)</option>
                            <option value="N">None (N)</option>
                          </select>
                        </label>
                      ))}
                    </div>
                    <button
                      type="button"
                      className="pb"
                      style={{ marginTop: 12 }}
                      onClick={async () => {
                        if (!onCreateCustomRole || !crName.trim()) return;
                        await onCreateCustomRole({
                          name: crName.trim(),
                          display_name: crDisplay.trim() || crName.trim(),
                          description: crDesc.trim(),
                          permissions: crPerms,
                        });
                        onClose();
                      }}
                    >
                      Save Custom Role &amp; Apply Matrix
                    </button>
                  </div>
                )}

                {drawer.adminKind === 'twoFactor' && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    {onSetup2fa && (
                      <button
                        type="button"
                        className="sec"
                        onClick={async () => {
                          const res = await onSetup2fa();
                          if (res) setTotpSetupInfo({ secret: res.secret, otpauth_uri: res.otpauth_uri });
                        }}
                      >
                        1. Generate Authenticator Secret (RFC 6238)
                      </button>
                    )}
                    {totpSetupInfo && (
                      <div className="df" style={{ marginTop: 8 }}>
                        {`Secret: ${totpSetupInfo.secret}\nURI: ${totpSetupInfo.otpauth_uri}`}
                      </div>
                    )}
                    <label style={{ marginTop: 8 }}>
                      2. Enter 6-Digit Authenticator Code
                      <input
                        value={totpTokenInput}
                        placeholder="e.g. 123456"
                        onChange={(e) => setTotpTokenInput(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      {onEnable2fa && (
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            await onEnable2fa(totpTokenInput.trim());
                            onClose();
                          }}
                        >
                          Enable &amp; Verify 2FA
                        </button>
                      )}
                    </div>
                    {onDisable2fa && (
                      <div style={{ marginTop: 14, paddingTop: 10, borderTop: '1px solid var(--ln)' }}>
                        <label>
                          Disable 2FA (Current Password)
                          <input
                            type="password"
                            value={totpPassInput}
                            placeholder="Confirm password to disable 2FA"
                            onChange={(e) => setTotpPassInput(e.target.value)}
                          />
                        </label>
                        <button
                          type="button"
                          className="sec"
                          style={{ marginTop: 6, color: 'var(--bd)' }}
                          onClick={async () => {
                            await onDisable2fa(totpPassInput, totpTokenInput.trim() || undefined);
                            onClose();
                          }}
                        >
                          Disable 2FA
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {drawer.projectKind === 'task' && drawer.taskCode && onSaveTaskPr && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      GitHub / GitLab PR Link
                      <div style={{ display: 'flex', gap: 6 }}>
                        <input
                          placeholder="https://github.com/nuvam/repo/pull/42"
                          value={taskPrInput}
                          onChange={(e) => setTaskPrInput(e.target.value)}
                        />
                        <button
                          type="button"
                          className="pb"
                          onClick={async () => {
                            await onSaveTaskPr(drawer.taskCode!, taskPrInput.trim());
                          }}
                        >
                          Save PR
                        </button>
                      </div>
                    </label>
                  </div>
                )}

                {drawer.projectKind === 'release' && drawer.entityId && onSignoffRelease && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Release Changelog Note (synced to KB)
                      <input
                        value={relSignoffNotes}
                        onChange={(e) => setRelSignoffNotes(e.target.value)}
                      />
                    </label>
                  </div>
                )}

                {payOpen && drawer.entityId && onRecordPayment && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Payment amount (₹)
                      <input
                        type="number"
                        placeholder="e.g. 50000"
                        value={payAmount}
                        onChange={(e) => setPayAmount(e.target.value)}
                      />
                    </label>
                    <label>
                      Mode &amp; UTR reference
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.5fr', gap: 8 }}>
                        <select value={payMode} onChange={(e) => setPayMode(e.target.value as 'UPI' | 'NEFT' | 'RTGS' | 'CHEQUE')}>
                          <option value="NEFT">NEFT</option>
                          <option value="UPI">UPI</option>
                          <option value="RTGS">RTGS</option>
                          <option value="CHEQUE">Cheque</option>
                        </select>
                        <input
                          placeholder="UTR / Txn ID"
                          value={payUtr}
                          onChange={(e) => setPayUtr(e.target.value)}
                        />
                      </div>
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const amt = Number(payAmount);
                          if (!amt || amt <= 0) return;
                          await onRecordPayment(drawer.entityId!, {
                            amount: amt,
                            payment_mode: payMode,
                            utr_reference: payUtr.trim() || undefined,
                          });
                          setPayOpen(false);
                          onClose();
                        }}
                      >
                        Post Payment
                      </button>
                    </div>
                  </div>
                )}

                {cnOpen && drawer.entityId && onCreditNote && (
                  <div className="fm" style={{ marginTop: 12 }}>
                    <label>
                      Credit note reason
                      <input value={cnReason} onChange={(e) => setCnReason(e.target.value)} />
                    </label>
                    <label>
                      Subtotal excl. GST (₹)
                      <input
                        type="number"
                        placeholder="e.g. 10000"
                        value={cnSubtotal}
                        onChange={(e) => setCnSubtotal(e.target.value)}
                      />
                    </label>
                    <div className="row" style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="pb"
                        onClick={async () => {
                          const sub = Number(cnSubtotal);
                          if (!sub || sub <= 0) return;
                          await onCreditNote(drawer.entityId!, { reason: cnReason.trim() || 'Credit note', subtotal: sub });
                          setCnOpen(false);
                          onClose();
                        }}
                      >
                        Issue Credit Note
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </>
      )}
    </aside>
  );
}

export function CommandPalette({
  open,
  commands,
  onClose,
}: {
  open: boolean;
  commands: CommandItem[];
  onClose: () => void;
}) {
  const [query, setQuery] = useState('');
  const [selectedIdx, setSelectedIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setSelectedIdx(0);
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  if (!open) return null;

  const q = query.toLowerCase();
  const filtered = commands
    .filter((c) => (c.label + ' ' + c.category).toLowerCase().includes(q))
    .slice(0, 9);

  return (
    <div className="pal" role="dialog" aria-label="Command palette">
      <input
        ref={inputRef}
        value={query}
        placeholder="Jump to a module, invoice, project, intern or SOP…"
        onChange={(e) => {
          setQuery(e.target.value);
          setSelectedIdx(0);
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setSelectedIdx((i) => Math.min(i + 1, Math.max(0, filtered.length - 1)));
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setSelectedIdx((i) => Math.max(0, i - 1));
          } else if (e.key === 'Enter' && filtered[selectedIdx]) {
            e.preventDefault();
            onClose();
            filtered[selectedIdx].action();
          }
        }}
      />
      <ul>
        {filtered.map((cmd, idx) => (
          <li
            key={`${cmd.category}-${cmd.label}`}
            className={idx === selectedIdx ? 'on' : ''}
            onClick={() => {
              onClose();
              cmd.action();
            }}
          >
            {cmd.label}
            <small>{cmd.category}</small>
          </li>
        ))}
        {filtered.length === 0 && (
          <li style={{ color: 'var(--mu)', cursor: 'default' }}>No matching commands</li>
        )}
      </ul>
    </div>
  );
}

export function PolicySignatureModal({
  open,
  policyName,
  userName,
  onClose,
  onAcknowledge,
}: {
  open: boolean;
  policyName: string;
  userName: string;
  onClose: () => void;
  onAcknowledge: (payload: { policy_name: string; typed_signature: string }) => Promise<void> | void;
}) {
  const [typedSig, setTypedSig] = useState(userName || '');
  const [agreed, setAgreed] = useState(false);

  useEffect(() => {
    if (open) {
      setTypedSig(userName || '');
      setAgreed(false);
    }
  }, [open, userName]);

  if (!open) return null;

  return (
    <div
      className="pal"
      role="dialog"
      aria-label="NDA & IP Policy E-Signature"
      style={{ maxWidth: 540, padding: 20 }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <h3 style={{ margin: 0 }}>{policyName} — Mandatory E-Signature</h3>
        <button type="button" className="ib" onClick={onClose} aria-label="Close modal">
          ✕
        </button>
      </div>
      <div
        style={{
          fontSize: 13,
          lineHeight: 1.5,
          padding: 12,
          border: '1px solid var(--ln)',
          borderRadius: 8,
          background: 'var(--bg)',
          maxHeight: 180,
          overflowY: 'auto',
          marginBottom: 12,
        }}
      >
        <p style={{ marginTop: 0 }}>
          <b>Confidentiality &amp; Intellectual Property Assignment:</b> All source code, hardware schematics,
          architectures, datasets, and client deliverables authored during engagement with Nuvam Infotech belong
          exclusively to the company. Unencrypted PII/KYC fields must never be exported outside approved channels.
        </p>
        <p style={{ marginBottom: 0 }}>
          Acknowledging this policy unlocks module access across PeopleSync and binds your electronic signature
          with IP and timestamp audit verification.
        </p>
      </div>
      <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, marginBottom: 12 }}>
        <input
          type="checkbox"
          checked={agreed}
          onChange={(e) => setAgreed(e.target.checked)}
          style={{ width: 'auto', marginTop: 0 }}
        />
        I have read and agree to all confidentiality, POSH, and IP assignment clauses.
      </label>
      <label style={{ display: 'block', fontSize: 12, fontWeight: 600 }}>
        Typed Legal Signature (Full Name)
        <input
          value={typedSig}
          placeholder="Type your full name to e-sign"
          onChange={(e) => setTypedSig(e.target.value)}
          style={{ marginTop: 4 }}
        />
      </label>
      <div className="row" style={{ marginTop: 14, justifyContent: 'flex-end' }}>
        <button type="button" className="sec" onClick={onClose}>
          Later
        </button>
        <button
          type="button"
          className="pb"
          disabled={!agreed || typedSig.trim().length < 2}
          onClick={() =>
            onAcknowledge({
              policy_name: policyName,
              typed_signature: typedSig.trim(),
            })
          }
        >
          E-Sign &amp; Unlock Access
        </button>
      </div>
    </div>
  );
}

