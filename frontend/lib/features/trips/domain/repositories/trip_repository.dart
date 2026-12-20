import '../entities/trip_entity.dart';

abstract class TripRepository {
  Future<TripEntity> createTrip({
    required String name,
    String? origin,
    String? destination,
    DateTime? tripStartDate,
    DateTime? tripEndDate,
    String? coverImageUrl,
  });

  Future<List<TripEntity>> getMyTrips({String? status});

  Future<TripEntity> getTripDetails(String tripId);

  Future<({String message, String? inviteToken, String? joinUrl})> inviteMember({
    required String tripId,
    required String type, // 'friend', 'email', 'whatsapp', 'link'
    String? friendId,
    String? username,
    String? email,
    String? phone,
  });

  Future<TripEntity> joinViaToken(String token);

  Future<GroupConsensusEntity> getGroupConsensus(String tripId);

  Future<GroupConsensusEntity> updateGroupConsensus({
    required String tripId,
    String? preferredStartTime,
    String? origin,
    String? destination,
  });

  Future<void> removeMember({
    required String tripId,
    required String userId,
  });

  Future<void> assignRole({
    required String tripId,
    required String userId,
    required String role,
  });

  Future<List<Map<String, dynamic>>> searchPlaces(String query);
}
