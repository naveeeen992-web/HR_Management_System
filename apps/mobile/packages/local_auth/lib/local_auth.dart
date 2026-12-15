import 'package:flutter/services.dart';

class AuthenticationOptions {
  const AuthenticationOptions({
    this.biometricOnly = false,
    this.stickyAuth = false,
    this.useErrorDialogs = true,
  });

  final bool biometricOnly;
  final bool stickyAuth;
  final bool useErrorDialogs;
}

class LocalAuthentication {
  static const MethodChannel _channel = MethodChannel('plugins.flutter.io/local_auth');

  Future<bool> get canCheckBiometrics async {
    try {
      final result = await _channel.invokeMethod<bool>('canCheckBiometrics');
      return result ?? false;
    } on PlatformException {
      return false;
    } on MissingPluginException {
      return false;
    }
  }

  Future<bool> isDeviceSupported() async {
    try {
      final result = await _channel.invokeMethod<bool>('isDeviceSupported');
      return result ?? false;
    } on PlatformException {
      return false;
    } on MissingPluginException {
      return false;
    }
  }

  Future<bool> authenticate({
    required String localizedReason,
    AuthenticationOptions options = const AuthenticationOptions(),
  }) async {
    try {
      final result = await _channel.invokeMethod<bool>('authenticate', <String, dynamic>{
        'localizedReason': localizedReason,
        'biometricOnly': options.biometricOnly,
        'stickyAuth': options.stickyAuth,
        'useErrorDialogs': options.useErrorDialogs,
      });
      return result ?? false;
    } on PlatformException {
      return false;
    } on MissingPluginException {
      return false;
    }
  }
}
