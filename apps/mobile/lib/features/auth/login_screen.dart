import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/config.dart';
import '../../core/providers.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _emailCtrl = TextEditingController(text: 'founder@nuvam.in');
  final _passCtrl = TextEditingController(text: 'Founder#Nuvam26');
  final _totpCtrl = TextEditingController();
  late final TextEditingController _urlCtrl;
  bool _showUrl = false;

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: AppConfig.defaultBaseUrl);
  }

  @override
  void dispose() {
    _emailCtrl.dispose();
    _passCtrl.dispose();
    _totpCtrl.dispose();
    _urlCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authProvider);

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        children: [
                          Container(
                            width: 38,
                            height: 38,
                            decoration: BoxDecoration(
                              color: PeopleSyncTheme.indigo,
                              borderRadius: BorderRadius.circular(10),
                            ),
                            alignment: Alignment.center,
                            child: const Text(
                              'P',
                              style: TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.w800,
                                fontSize: 18,
                              ),
                            ),
                          ),
                          const SizedBox(width: 12),
                          const Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'PeopleSync Mobile',
                                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                                ),
                                Text(
                                  'VisionGate · Approvals · Expenses',
                                  style: TextStyle(fontSize: 12, color: PeopleSyncTheme.muted),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 18),
                      TextField(
                        controller: _emailCtrl,
                        keyboardType: TextInputType.emailAddress,
                        decoration: const InputDecoration(labelText: 'Work Email'),
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        controller: _passCtrl,
                        obscureText: true,
                        decoration: const InputDecoration(labelText: 'Password'),
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        controller: _totpCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          labelText: 'TOTP 2FA Code (if enabled)',
                          hintText: '6-digit code',
                        ),
                      ),
                      const SizedBox(height: 8),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton(
                          onPressed: () => setState(() => _showUrl = !_showUrl),
                          child: Text(_showUrl ? 'Hide API Host' : 'Configure FastAPI Host'),
                        ),
                      ),
                      if (_showUrl) ...[
                        TextField(
                          controller: _urlCtrl,
                          decoration: const InputDecoration(labelText: 'Backend API Base URL'),
                        ),
                        const SizedBox(height: 10),
                      ],
                      if (auth.error != null) ...[
                        Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: PeopleSyncTheme.danger.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            auth.error!,
                            style: const TextStyle(color: PeopleSyncTheme.danger, fontSize: 12),
                          ),
                        ),
                        const SizedBox(height: 10),
                      ],
                      FilledButton(
                        onPressed: auth.loading
                            ? null
                            : () async {
                                await ref.read(authProvider.notifier).signIn(
                                      email: _emailCtrl.text,
                                      password: _passCtrl.text,
                                      totpCode: _totpCtrl.text,
                                      baseUrlOverride: _urlCtrl.text,
                                    );
                              },
                        style: FilledButton.styleFrom(
                          backgroundColor: PeopleSyncTheme.indigo,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                        child: auth.loading
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Text('Sign In to Companion App'),
                      ),
                      const SizedBox(height: 14),
                      const Text(
                        'Quick Role Fill',
                        style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: PeopleSyncTheme.muted),
                      ),
                      const SizedBox(height: 6),
                      Wrap(
                        spacing: 6,
                        runSpacing: 6,
                        children: [
                          _roleChip('Founder', 'founder@nuvam.in', 'Founder#Nuvam26'),
                          _roleChip('Operations', 'ops@nuvam.in', 'Ops#Nuvam26'),
                          _roleChip('Engineer', 'divya@nuvam.in', 'Eng#Nuvam26'),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _roleChip(String label, String email, String pw) {
    return ActionChip(
      label: Text(label, style: const TextStyle(fontSize: 12)),
      onPressed: () {
        _emailCtrl.text = email;
        _passCtrl.text = pw;
      },
    );
  }
}
