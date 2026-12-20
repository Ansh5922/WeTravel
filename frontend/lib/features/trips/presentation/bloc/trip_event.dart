import 'package:equatable/equatable.dart';

abstract class TripEvent extends Equatable {
  const TripEvent();

  @override
  List<Object?> get props => [];
}

class TripsFetchRequested extends TripEvent {
  final String? statusFilter;

  const TripsFetchRequested({this.statusFilter});

  @override
  List<Object?> get props => [statusFilter];
}

class TripDetailsRequested extends TripEvent {
  final String tripId;

  const TripDetailsRequested(this.tripId);

  @override
  List<Object?> get props => [tripId];
}

class TripCreateRequested extends TripEvent {
  final String name;
  final String? origin;
  final String? destination;
  final DateTime? tripStartDate;
  final DateTime? tripEndDate;
  final String? coverImageUrl;

  const TripCreateRequested({
    required this.name,
    this.origin,
    this.destination,
    this.tripStartDate,
    this.tripEndDate,
    this.coverImageUrl,
  });

  @override
  List<Object?> get props => [name, origin, destination, tripStartDate, tripEndDate, coverImageUrl];
}

class TripInviteMemberRequested extends TripEvent {
  final String tripId;
  final String type; // 'friend', 'username', 'email', 'whatsapp', 'link'
  final String? friendId;
  final String? username;
  final String? email;
  final String? phone;

  const TripInviteMemberRequested({
    required this.tripId,
    required this.type,
    this.friendId,
    this.username,
    this.email,
    this.phone,
  });

  @override
  List<Object?> get props => [tripId, type, friendId, username, email, phone];
}

class TripJoinViaTokenRequested extends TripEvent {
  final String token;

  const TripJoinViaTokenRequested(this.token);

  @override
  List<Object?> get props => [token];
}

class GroupConsensusRequested extends TripEvent {
  final String tripId;

  const GroupConsensusRequested(this.tripId);

  @override
  List<Object?> get props => [tripId];
}

class TripRemoveMemberRequested extends TripEvent {
  final String tripId;
  final String userId;

  const TripRemoveMemberRequested({
    required this.tripId,
    required this.userId,
  });

  @override
  List<Object?> get props => [tripId, userId];
}

class TripAssignRoleRequested extends TripEvent {
  final String tripId;
  final String userId;
  final String role;

  const TripAssignRoleRequested({
    required this.tripId,
    required this.userId,
    required this.role,
  });

  @override
  List<Object?> get props => [tripId, userId, role];
}

class TripUpdateConsensusRequested extends TripEvent {
  final String tripId;
  final String? preferredStartTime;
  final String? origin;
  final String? destination;

  const TripUpdateConsensusRequested({
    required this.tripId,
    this.preferredStartTime,
    this.origin,
    this.destination,
  });

  @override
  List<Object?> get props => [tripId, preferredStartTime, origin, destination];
}
