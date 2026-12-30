package main

import (
	pb "github.com/openconfig/gnmi/proto/gnmi"
	"testing"
)

func update(value string, stamp int64) *pb.SubscribeResponse {
	p := path("state")
	return &pb.SubscribeResponse{Response: &pb.SubscribeResponse_Update{Update: &pb.Notification{
		Timestamp: stamp, Prefix: &pb.Path{Elem: p.Elem[:2]},
		Update: []*pb.Update{{Path: &pb.Path{Elem: p.Elem[2:]}, Val: &pb.TypedValue{Value: &pb.TypedValue_JsonIetfVal{JsonIetfVal: []byte("\"" + value + "\"")}}}},
	}}}
}

func TestChangeAndRestore(t *testing.T) {
	var s streamState
	sync := &pb.SubscribeResponse{Response: &pb.SubscribeResponse_SyncResponse{SyncResponse: true}}
	events := []*pb.SubscribeResponse{update(before, 1), sync, update(before, 2), update(after, 3), update(after, 4), update(before, 5)}
	for i, want := range []string{"", "initial", "", "changed", "", "restored"} {
		if got := s.accept(events[i], "state", false); got != want {
			t.Fatalf("event %d got %s", i, got)
		}
	}
}

func TestSamplesNeedDistinctTimestamps(t *testing.T) {
	s := streamState{synced: true, stamp: 1}
	for i, stamp := range []int64{1, 2, 2, 3} {
		if got := s.accept(update(before, stamp), "state", true); (i == 3) != (got == "repeated") {
			t.Fatal("sample timing")
		}
	}
}

func TestRejectOtherPathsAndValues(t *testing.T) {
	var s streamState
	sync := &pb.SubscribeResponse{Response: &pb.SubscribeResponse_SyncResponse{SyncResponse: true}}
	if s.accept(sync, "state", false) != "invalid-sync" {
		t.Fatal("missing initial value")
	}
	n := update(before, 1)
	n.GetUpdate().Prefix.Elem[1].Key["name"] = "Loopback111"
	if s.accept(n, "state", false) != "different-path" {
		t.Fatal("wrong interface")
	}
	if s.accept(update(before, 1), "config", false) != "different-path" {
		t.Fatal("wrong branch")
	}
	n = update(before, 1)
	n.GetUpdate().Prefix.Origin = "eos_native"
	if s.accept(n, "state", false) != "different-path" {
		t.Fatal("wrong origin")
	}
	if s.accept(update("private", 1), "state", false) != "different-value" {
		t.Fatal("arbitrary value")
	}
	n = update(before, 1)
	n.GetUpdate().Delete = []*pb.Path{path("state")}
	if s.accept(n, "state", false) != "invalid-update" {
		t.Fatal("deleted target")
	}
}
