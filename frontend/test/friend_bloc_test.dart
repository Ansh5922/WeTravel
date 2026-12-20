import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/friends/data/models/friend_model.dart';
import 'package:frontend/features/friends/domain/entities/friend_entity.dart';
import 'package:frontend/features/friends/domain/repositories/friend_repository.dart';
import 'package:frontend/features/friends/domain/usecases/friend_usecases.dart';
import 'package:frontend/features/friends/presentation/bloc/friend_bloc.dart';
import 'package:frontend/features/friends/presentation/bloc/friend_event.dart';
import 'package:frontend/features/friends/presentation/bloc/friend_state.dart';

class FakeFriendRepository implements FriendRepository {
  List<FriendEntity>? friendsToReturn;
  List<FriendRequestEntity>? requestsToReturn;
  Exception? exceptionToThrow;
  Exception? sentRequestsExceptionToThrow;

  @override
  Future<List<FriendEntity>> getFriends() async {
    if (exceptionToThrow != null) throw exceptionToThrow!;
    return friendsToReturn ??
        const [
          FriendEntity(
            id: 'f_1',
            userId: 'usr_2',
            username: 'alex',
            fullName: 'Alex Smith',
          )
        ];
  }

  @override
  Future<List<FriendRequestEntity>> getPendingRequests() async {
    if (exceptionToThrow != null) throw exceptionToThrow!;
    return requestsToReturn ??
        const [
          FriendRequestEntity(
            id: 'fr_1',
            requesterId: 'usr_3',
            addresseeId: 'usr_1',
            status: 'pending',
            requesterUsername: 'sam',
            requesterFullName: 'Sam Wilson',
          )
        ];
  }

  @override
  Future<FriendRequestEntity> sendFriendRequest(String username) async {
    if (exceptionToThrow != null) throw exceptionToThrow!;
    return FriendRequestEntity(
      id: 'fr_new',
      requesterId: 'usr_1',
      addresseeId: 'usr_target',
      status: 'pending',
      requesterUsername: 'me',
      requesterFullName: 'Me',
    );
  }

  @override
  Future<List<SentFriendRequestEntity>> getSentRequests() async {
    if (sentRequestsExceptionToThrow != null) throw sentRequestsExceptionToThrow!;
    if (exceptionToThrow != null) throw exceptionToThrow!;
    return [
      SentFriendRequestEntity(
        id: 'sfr_1',
        requesterId: 'usr_1',
        receiverId: 'usr_9',
        status: 'pending',
        receiverUsername: 'maya',
        receiverFullName: 'Maya Patel',
        createdAt: DateTime.now(),
      ),
    ];
  }

  @override
  Future<FriendRequestEntity> respondToFriendRequest(String friendshipId, String action) async {
    if (exceptionToThrow != null) throw exceptionToThrow!;
    return FriendRequestEntity(
      id: friendshipId,
      requesterId: 'usr_3',
      addresseeId: 'usr_1',
      status: action == 'accept' ? 'accepted' : 'rejected',
      requesterUsername: 'sam',
      requesterFullName: 'Sam Wilson',
    );
  }
}

void main() {
  group('FriendModel JSON Parsing', () {
    test('FriendModel.fromJson parses friend payload', () {
      final json = {
        'id': 'f_100',
        'userId': 'usr_50',
        'friend': {
          'id': 'usr_50',
          'username': 'john_doe',
          'fullName': 'John Doe',
          'avatarUrl': 'https://example.com/avatar.jpg'
        }
      };

      final model = FriendModel.fromJson(json);

      expect(model.id, 'f_100');
      expect(model.username, 'john_doe');
      expect(model.fullName, 'John Doe');
      expect(model.avatarUrl, 'https://example.com/avatar.jpg');
    });

    test('FriendRequestModel.fromJson parses backend user and requester formats', () {
      final json = {
        'id': 'fr_101',
        'userId': 'usr_sender_99',
        'friendId': 'usr_recipient_1',
        'status': 'pending',
        'user': {
          'id': 'usr_sender_99',
          'username': 'travel_buddy',
          'fullName': 'Buddy User',
          'avatarUrl': null,
        }
      };

      final model = FriendRequestModel.fromJson(json);

      expect(model.id, 'fr_101');
      expect(model.requesterId, 'usr_sender_99');
      expect(model.addresseeId, 'usr_recipient_1');
      expect(model.status, 'pending');
      expect(model.requesterUsername, 'travel_buddy');
      expect(model.requesterFullName, 'Buddy User');
    });
  });

  group('FriendBloc Unit Tests', () {
    late FakeFriendRepository fakeRepository;
    late FriendBloc friendBloc;

    setUp(() {
      fakeRepository = FakeFriendRepository();
      friendBloc = FriendBloc(
        getFriendsUseCase: GetFriendsUseCase(fakeRepository),
        getPendingFriendRequestsUseCase: GetPendingFriendRequestsUseCase(fakeRepository),
        sendFriendRequestUseCase: SendFriendRequestUseCase(fakeRepository),
        respondFriendRequestUseCase: RespondFriendRequestUseCase(fakeRepository),
        getSentFriendRequestsUseCase: GetSentFriendRequestsUseCase(fakeRepository),
      );
    });

    tearDown(() {
      friendBloc.close();
    });

    test('initial state is FriendInitialState', () {
      expect(friendBloc.state, isA<FriendInitialState>());
    });

    test('FriendsFetchRequested success emits FriendsLoadedState', () async {
      friendBloc.add(const FriendsFetchRequested());
      await Future.delayed(const Duration(milliseconds: 50));

      expect(friendBloc.state, isA<FriendsLoadedState>());
      final loaded = friendBloc.state as FriendsLoadedState;
      expect(loaded.friends.length, 1);
      expect(loaded.pendingRequests.length, 1);
    });

    test('FriendSendRequestRequested sends request and refreshes lists', () async {
      friendBloc.add(const FriendSendRequestRequested('sam'));
      await Future.delayed(const Duration(milliseconds: 50));

      expect(friendBloc.state, isA<FriendsLoadedState>());
      final loaded = friendBloc.state as FriendsLoadedState;
      expect(loaded.successMessage, contains('Friend request sent'));
    });

    test('FriendRespondRequestRequested accepts request and updates state', () async {
      friendBloc.add(const FriendRespondRequestRequested(
        friendshipId: 'fr_1',
        action: 'accept',
      ));
      await Future.delayed(const Duration(milliseconds: 50));

      expect(friendBloc.state, isA<FriendsLoadedState>());
      final loaded = friendBloc.state as FriendsLoadedState;
      expect(loaded.successMessage, contains('accepted'));
    });

    test('FriendsFetchRequested still loads friends when getSentRequests fails', () async {
      fakeRepository.sentRequestsExceptionToThrow = Exception('Unknown argument createdAt');
      friendBloc.add(const FriendsFetchRequested());
      await Future.delayed(const Duration(milliseconds: 50));

      expect(friendBloc.state, isA<FriendsLoadedState>());
      final loaded = friendBloc.state as FriendsLoadedState;
      expect(loaded.friends.length, 1);
      expect(loaded.pendingRequests.length, 1);
      expect(loaded.sentRequests, isEmpty);
    });
  });
}
