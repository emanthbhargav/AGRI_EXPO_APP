import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/user_profile.dart';
import '../network/error_mapper.dart';
import 'app_providers.dart';

enum AuthStatus { initializing, signedOut, signedIn }

@immutable
class AuthState {
  const AuthState({
    required this.status,
    this.profile,
    this.submitting = false,
    this.error,
  });

  const AuthState.initializing() : this(status: AuthStatus.initializing);
  const AuthState.signedOut({bool submitting = false, AppError? error})
    : this(status: AuthStatus.signedOut, submitting: submitting, error: error);

  final AuthStatus status;
  final UserProfile? profile;

  /// True while a sign-in or sign-out request is running.
  final bool submitting;

  /// Last sign-in failure (localized by the UI).
  final AppError? error;

  bool get isSignedIn => status == AuthStatus.signedIn;
  bool get isInitializing => status == AuthStatus.initializing;
}

/// Owns session restore, sign-in and sign-out.
///
/// Sign-out clears the offline cache and tears down live data/realtime
/// (doc 02 S-18, doc 01 §12.4).
class AuthController extends Notifier<AuthState> {
  int _generation = 0;

  @override
  AuthState build() {
    final generation = ++_generation;
    Future.microtask(() => _restore(generation));
    return const AuthState.initializing();
  }

  Future<void> _restore(int generation) async {
    if (generation != _generation) return;
    try {
      final profile = await ref.read(authRepositoryProvider).restoreSession();
      if (generation != _generation) return;
      state = profile == null
          ? const AuthState.signedOut()
          : AuthState(status: AuthStatus.signedIn, profile: profile);
    } catch (_) {
      if (generation != _generation) return;
      state = const AuthState.signedOut();
    }
  }

  /// Signs in with email/password. Returns true on success; on failure
  /// [AuthState.error] carries a mapped [AppError].
  Future<bool> signIn({required String email, required String password}) async {
    if (state.submitting) return false;
    state = AuthState(
      status: AuthStatus.signedOut,
      submitting: true,
      error: null,
    );
    try {
      final profile = await ref
          .read(authRepositoryProvider)
          .signInWithPassword(email: email.trim(), password: password);
      state = AuthState(status: AuthStatus.signedIn, profile: profile);
      return true;
    } catch (error) {
      state = AuthState(
        status: AuthStatus.signedOut,
        submitting: false,
        error: mapError(error),
      );
      return false;
    }
  }

  void clearError() {
    if (state.error == null) return;
    state = AuthState(
      status: state.status,
      profile: state.profile,
      submitting: state.submitting,
    );
  }

  /// Signs out, clears cached farm data and resets dependent live state.
  Future<void> signOut() async {
    if (state.submitting) return;
    state = AuthState(
      status: state.status,
      profile: state.profile,
      submitting: true,
    );
    try {
      await ref.read(authRepositoryProvider).signOut();
    } finally {
      try {
        await ref.read(cacheProvider).clear();
      } catch (_) {
        // Cache clearing is best effort; never block sign-out.
      }
      try {
        await ref.read(realtimeServiceProvider).unsubscribe();
      } catch (_) {
        // Ignore teardown errors.
      }
      state = const AuthState.signedOut();
    }
  }
}

final authControllerProvider = NotifierProvider<AuthController, AuthState>(
  AuthController.new,
);

/// Signed-in user profile (null while signed out/restoring).
final currentProfileProvider = Provider<UserProfile?>((ref) {
  return ref.watch(authControllerProvider.select((s) => s.profile));
});

final authStatusProvider = Provider<AuthStatus>((ref) {
  return ref.watch(authControllerProvider.select((s) => s.status));
});

final isSignedInProvider = Provider<bool>((ref) {
  return ref.watch(authStatusProvider) == AuthStatus.signedIn;
});
