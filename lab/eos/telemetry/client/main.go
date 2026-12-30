// A read-only subscriber for a disposable, network-isolated cEOS guest.
// Its endpoint, identity, paths and expected values are fixed. Never print wire data.
package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"strings"
	"time"

	pb "github.com/openconfig/gnmi/proto/gnmi"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	"google.golang.org/grpc/metadata"
	"google.golang.org/grpc/status"
)

const (
	portName = "Loopback110"
	before   = "ROSETTA-INITIAL"
	after    = "ROSETTA-CHANGED"
)

func path(branch string) *pb.Path {
	return &pb.Path{Elem: []*pb.PathElem{
		{Name: "interfaces"},
		{Name: "interface", Key: map[string]string{"name": portName}},
		{Name: branch}, {Name: "description"},
	}}
}

// Accept a split prefix and path only if the entire key and leaf match.
func matches(prefix, suffix *pb.Path, branch string) bool {
	var full []*pb.PathElem
	for _, p := range []*pb.Path{prefix, suffix} {
		if len(p.GetElement()) != 0 || (p.GetOrigin() != "" && p.GetOrigin() != "openconfig") {
			return false
		}
		full = append(full, p.GetElem()...)
	}
	expected := path(branch).Elem
	if len(full) != len(expected) {
		return false
	}
	for i, elem := range full {
		if strings.TrimPrefix(elem.GetName(), "openconfig-interfaces:") != expected[i].Name ||
			len(elem.GetKey()) != len(expected[i].Key) || elem.GetKey()["name"] != expected[i].Key["name"] {
			return false
		}
	}
	return true
}

func description(v *pb.TypedValue) string {
	if s := v.GetStringVal(); s != "" {
		return s
	}
	b := v.GetJsonIetfVal()
	if b == nil {
		b = v.GetJsonVal()
	}
	var text string
	if json.Unmarshal(b, &text) != nil {
		return ""
	}
	return text
}

type streamState struct {
	synced, baseline bool
	stage            int
	stamp            int64
}

func (s *streamState) accept(response *pb.SubscribeResponse, branch string, sample bool) string {
	if response.GetSyncResponse() {
		if s.synced || !s.baseline {
			return "invalid-sync"
		}
		s.synced = true
		return "initial"
	}
	n := response.GetUpdate()
	if n == nil || len(n.Delete) != 0 || len(n.Update) != 1 || n.Timestamp <= 0 {
		return "invalid-update"
	}
	u := n.Update[0]
	if !matches(n.Prefix, u.Path, branch) {
		return "different-path"
	}
	value := description(u.Val)
	if value != before && value != after {
		return "different-value"
	}
	if !s.synced {
		if value != before {
			return "different-baseline"
		}
		s.baseline = true
		s.stamp = n.Timestamp
		return ""
	}
	if n.Timestamp < s.stamp {
		return "out-of-order"
	}
	if sample {
		if value != before {
			return "different-sample"
		}
		if n.Timestamp == s.stamp {
			return ""
		}
		s.stamp = n.Timestamp
		s.stage++
		if s.stage == 2 {
			return "repeated"
		}
		return ""
	}
	if s.stage == 0 && value == after {
		s.stage = 1
		s.stamp = n.Timestamp
		return "changed"
	}
	if s.stage == 1 && value == before && n.Timestamp > s.stamp {
		s.stage = 2
		return "restored"
	}
	return ""
}

func run() string {
	if len(os.Args) != 3 {
		return "input-error"
	}
	branch, mode := os.Args[1], os.Args[2]
	if (branch != "config" && branch != "state") || (mode != "change" && mode != "sample") {
		return "input-error"
	}
	login := bufio.NewScanner(os.Stdin)
	if !login.Scan() || !regexp.MustCompile("^[a-f0-9]{48}$").MatchString(login.Text()) {
		return "input-error"
	}
	ctx, cancel := context.WithTimeout(context.Background(), 85*time.Second)
	defer cancel()
	ctx = metadata.NewOutgoingContext(ctx, metadata.Pairs("username", "rosetta-stream", "password", login.Text()))
	conn, err := grpc.NewClient("passthrough:///127.0.0.1:16030",
		grpc.WithTransportCredentials(insecure.NewCredentials()), grpc.WithNoProxy())
	if err != nil {
		return "client-error"
	}
	defer conn.Close()
	c := pb.NewGNMIClient(conn)
	stream, err := c.Subscribe(ctx)
	if err != nil {
		return status.Code(err).String()
	}
	sub := &pb.Subscription{Path: path(branch), Mode: pb.SubscriptionMode_ON_CHANGE}
	if mode == "sample" {
		sub.Mode = pb.SubscriptionMode_SAMPLE
		sub.SampleInterval = uint64(5 * time.Second)
	}
	list := &pb.SubscriptionList{Mode: pb.SubscriptionList_STREAM, Encoding: pb.Encoding_JSON_IETF, Subscription: []*pb.Subscription{sub}}
	err = stream.Send(&pb.SubscribeRequest{Request: &pb.SubscribeRequest_Subscribe{Subscribe: list}})
	if err != nil {
		return status.Code(err).String()
	}
	var s streamState
	for {
		response, err := stream.Recv()
		if err != nil {
			return status.Code(err).String()
		}
		result := s.accept(response, branch, mode == "sample")
		switch result {
		case "":
			continue
		case "initial", "changed":
			fmt.Println(result)
		default:
			return result
		}
	}
}

func main() {
	result := run()
	fmt.Println(result)
	if result != "restored" && result != "repeated" {
		os.Exit(1)
	}
}
