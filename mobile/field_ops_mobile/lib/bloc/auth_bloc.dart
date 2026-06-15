// AuthBloc — owns the app's authentication state machine.
//
// BLoC pattern recap (your interview answer): UI dispatches EVENTS, the bloc maps
// them to async work, and emits STATES. Widgets rebuild purely from state. The UI
// never calls repositories directly, so logic is testable without a widget tree.
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:equatable/equatable.dart';

import '../data/auth_repository.dart';

// ── Events ──
sealed class AuthEvent extends Equatable {
  const AuthEvent();
  @override
  List<Object?> get props => [];
}

/// Fired once at startup to decide login vs tasks screen.
class AuthCheckRequested extends AuthEvent {}

class LoginRequested extends AuthEvent {
  const LoginRequested(this.email, this.password);
  final String email;
  final String password;
  @override
  List<Object?> get props => [email, password];
}

class LogoutRequested extends AuthEvent {}

// ── States ──
enum AuthStatus { unknown, authenticated, unauthenticated, loading }

class AuthState extends Equatable {
  const AuthState({this.status = AuthStatus.unknown, this.error});
  final AuthStatus status;
  final String? error;

  AuthState copyWith({AuthStatus? status, String? error}) =>
      AuthState(status: status ?? this.status, error: error);

  @override
  List<Object?> get props => [status, error];
}

// ── Bloc ──
class AuthBloc extends Bloc<AuthEvent, AuthState> {
  AuthBloc(this._auth) : super(const AuthState()) {
    on<AuthCheckRequested>(_onCheck);
    on<LoginRequested>(_onLogin);
    on<LogoutRequested>(_onLogout);
  }

  final AuthRepository _auth;

  Future<void> _onCheck(AuthCheckRequested e, Emitter<AuthState> emit) async {
    final loggedIn = await _auth.isLoggedIn;
    emit(AuthState(
      status: loggedIn ? AuthStatus.authenticated : AuthStatus.unauthenticated,
    ));
  }

  Future<void> _onLogin(LoginRequested e, Emitter<AuthState> emit) async {
    emit(const AuthState(status: AuthStatus.loading));
    try {
      await _auth.login(e.email, e.password);
      emit(const AuthState(status: AuthStatus.authenticated));
    } catch (_) {
      // Backend returns the same message for bad email/password — don't leak which.
      emit(const AuthState(
        status: AuthStatus.unauthenticated,
        error: 'Incorrect email or password',
      ));
    }
  }

  Future<void> _onLogout(LogoutRequested e, Emitter<AuthState> emit) async {
    await _auth.logout();
    emit(const AuthState(status: AuthStatus.unauthenticated));
  }
}
