import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/config.dart';
import '../../core/providers.dart';

class ExpenseScreen extends ConsumerStatefulWidget {
  const ExpenseScreen({super.key});

  @override
  ConsumerState<ExpenseScreen> createState() => _ExpenseScreenState();
}

class _ExpenseScreenState extends ConsumerState<ExpenseScreen> {
  final ImagePicker _picker = ImagePicker();
  final _amountCtrl = TextEditingController();
  final _gstinCtrl = TextEditingController();
  final _inputGstCtrl = TextEditingController(text: '0');

  String _category = 'Cloud & Infra';
  String _costCenter = 'VisionGate';
  String _expenseType = 'CLAIM';
  Uint8List? _receiptBytes;
  String _receiptFilename = '';
  bool _submitting = false;
  String? _statusMsg;

  @override
  void dispose() {
    _amountCtrl.dispose();
    _gstinCtrl.dispose();
    _inputGstCtrl.dispose();
    super.dispose();
  }

  Future<void> _captureReceipt(ImageSource source) async {
    try {
      final XFile? file = await _picker.pickImage(
        source: source,
        imageQuality: 75,
        maxWidth: 1600,
      );
      if (file == null) return;
      final bytes = await file.readAsBytes();
      setState(() {
        _receiptBytes = bytes;
        _receiptFilename = file.name;
        _statusMsg = 'Attached ${file.name} (${(bytes.length / 1024).toStringAsFixed(1)} KB)';
      });
    } catch (_) {
      setState(() => _statusMsg = 'Camera unavailable on this runtime — attach sample or pick photo.');
    }
  }

  Future<void> _submitExpense() async {
    final amount = double.tryParse(_amountCtrl.text.trim()) ?? 0;
    if (amount <= 0) {
      setState(() => _statusMsg = 'Enter a valid expense amount in INR.');
      return;
    }
    setState(() => _submitting = true);
    final b64 = _receiptBytes != null ? base64Encode(_receiptBytes!) : '';
    final fname = _receiptFilename.isNotEmpty ? _receiptFilename : 'receipt.jpg';
    try {
      final api = ref.read(apiClientProvider);
      var receiptKey = '';
      if (b64.isNotEmpty) {
        receiptKey = await api.uploadExpenseReceipt(
          filename: fname,
          contentBase64: b64,
        );
      }
      final res = await api.submitExpense(
        category: _category,
        costCenter: _costCenter,
        amount: amount,
        expenseType: _expenseType,
        vendorGstin: _gstinCtrl.text.trim(),
        inputGstAmount: double.tryParse(_inputGstCtrl.text.trim()) ?? 0,
        receiptKey: receiptKey,
      );
      _amountCtrl.clear();
      setState(() {
        _receiptBytes = null;
        _receiptFilename = '';
        _statusMsg = 'Submitted ${res['reference'] ?? 'Expense'} for approval!';
      });
    } catch (_) {
      await ref.read(syncQueueProvider.notifier).enqueue('EXPENSE', {
        'category': _category,
        'cost_center': _costCenter,
        'amount': amount,
        'expense_type': _expenseType,
        'vendor_gstin': _gstinCtrl.text.trim(),
        'input_gst_amount': double.tryParse(_inputGstCtrl.text.trim()) ?? 0,
        'receipt_filename': fname,
        'receipt_base64': b64,
      });
      setState(() => _statusMsg = 'Offline: expense claim + receipt cached in SQLite queue.');
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'Expense Receipt Capture',
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  initialValue: _category,
                  decoration: const InputDecoration(labelText: 'Category'),
                  items: const ['Cloud & Infra', 'Travel', 'Equipment', 'Hardware', 'Office Ops']
                      .map((c) => DropdownMenuItem(value: c, child: Text(c)))
                      .toList(),
                  onChanged: (v) => setState(() => _category = v ?? _category),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _costCenter,
                        decoration: const InputDecoration(labelText: 'Cost Center'),
                        items: const ['VisionGate', 'COXBIT Portal', 'Overhead', 'Grants R&D']
                            .map((c) => DropdownMenuItem(value: c, child: Text(c)))
                            .toList(),
                        onChanged: (v) => setState(() => _costCenter = v ?? _costCenter),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        initialValue: _expenseType,
                        decoration: const InputDecoration(labelText: 'Type'),
                        items: const [
                          DropdownMenuItem(value: 'CLAIM', child: Text('Employee Claim')),
                          DropdownMenuItem(value: 'VENDOR_BILL', child: Text('Vendor Bill')),
                        ],
                        onChanged: (v) => setState(() => _expenseType = v ?? 'CLAIM'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _amountCtrl,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(labelText: 'Amount (INR ₹)'),
                ),
                if (_expenseType == 'VENDOR_BILL') ...[
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        flex: 2,
                        child: TextField(
                          controller: _gstinCtrl,
                          decoration: const InputDecoration(labelText: 'Vendor GSTIN (15-char)'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: TextField(
                          controller: _inputGstCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'Input GST (₹)'),
                        ),
                      ),
                    ],
                  ),
                ],
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => _captureReceipt(ImageSource.camera),
                        icon: const Icon(Icons.camera_alt_outlined, size: 18),
                        label: const Text('Camera Capture'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () => _captureReceipt(ImageSource.gallery),
                        icon: const Icon(Icons.photo_library_outlined, size: 18),
                        label: const Text('Gallery'),
                      ),
                    ),
                  ],
                ),
                if (_receiptBytes != null) ...[
                  const SizedBox(height: 10),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(10),
                    child: Image.memory(
                      _receiptBytes!,
                      height: 140,
                      fit: BoxFit.cover,
                    ),
                  ),
                ],
                const SizedBox(height: 14),
                FilledButton(
                  onPressed: _submitting ? null : _submitExpense,
                  style: FilledButton.styleFrom(
                    backgroundColor: PeopleSyncTheme.indigo,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                  ),
                  child: Text(_submitting ? 'Uploading Receipt & Submitting...' : 'Submit Expense Claim'),
                ),
                if (_statusMsg != null) ...[
                  const SizedBox(height: 10),
                  Text(_statusMsg!, style: const TextStyle(fontSize: 12.5, color: PeopleSyncTheme.muted)),
                ],
              ],
            ),
          ),
        ),
      ],
    );
  }
}
