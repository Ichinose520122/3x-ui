package sub

import (
	"encoding/json"
	"net/url"
	"slices"
	"testing"

	"github.com/goccy/go-yaml"

	"github.com/mhsanaei/3x-ui/v3/internal/database"
	"github.com/mhsanaei/3x-ui/v3/internal/database/model"
	"github.com/mhsanaei/3x-ui/v3/internal/xray"
)

func TestSharedInboundSubscription(t *testing.T) {
	setupInfoNodeTestDB(t)
	db := database.GetDB()
	client := &model.ClientRecord{
		Email: "shared@example.com", SubID: "shared-inbounds", Enable: true,
		UUID: "f1b9265f-26a8-4b75-9be2-c64a94b15de1", TotalGB: 100 * gb,
	}
	if err := db.Create(client).Error; err != nil {
		t.Fatal(err)
	}
	for i, label := range []string{"East", "West", "North"} {
		in := &model.Inbound{
			Id: 21 + i*10, UserId: 1, Enable: true, Tag: label, Remark: label, Port: 41001 + i,
			Protocol: model.VLESS, Settings: `{"clients":[]}`,
			StreamSettings: `{"network":"tcp","security":"none"}`,
		}
		if i == 1 {
			in.Remark = ""
		}
		if err := db.Create(in).Error; err != nil {
			t.Fatal(err)
		}
		if err := db.Create(&model.ClientInbound{ClientId: client.Id, InboundId: in.Id}).Error; err != nil {
			t.Fatal(err)
		}
		// Only one row, owned by the second inbound. The configured limit
		// lives on the client even if a node reports zero for the total.
		if i == 1 {
			row := &xray.ClientTraffic{
				InboundId: in.Id, Email: client.Email, Enable: true,
				Up: 15 * gb, Down: 5 * gb,
			}
			if err := db.Create(row).Error; err != nil {
				t.Fatal(err)
			}
		}
	}

	const host = "sub.example.com"
	s := NewSubService("{{INBOUND}}-{{EMAIL}}|{{TRAFFIC_USED}}|{{TRAFFIC_LEFT}}|{{TRAFFIC_TOTAL}}")
	s.subscriptionBody = true
	want := []string{
		"East-shared@example.com|20.00GB|80.00GB|100.00GB",
		"East-shared@example.com#2|20.00GB|80.00GB|100.00GB",
		"North|20.00GB|80.00GB|100.00GB",
	}
	check := func(format string, names []string) {
		t.Helper()
		if !slices.Equal(names, want) {
			t.Errorf("%s names = %q, want %q", format, names, want)
		}
	}
	links, _, _, traffic, err := s.GetSubs(client.SubID, host)
	if err != nil {
		t.Fatal(err)
	}
	if traffic.Up != 15*gb || traffic.Down != 5*gb || traffic.Total != 100*gb {
		t.Fatalf("shared traffic counted incorrectly: %+v", traffic)
	}
	var names []string
	for _, link := range links {
		u, err := url.Parse(link)
		if err != nil {
			t.Fatal(err)
		}
		names = append(names, u.Fragment)
	}
	check("raw", names)

	configs, header, err := NewSubJsonService("", "", "", "", s).GetJson(client.SubID, host, true)
	if err != nil {
		t.Fatal(err)
	}
	var entries []struct{ Remarks string }
	if err := json.Unmarshal([]byte(configs), &entries); err != nil {
		t.Fatal(err)
	}
	names = nil
	for _, entry := range entries {
		names = append(names, entry.Remarks)
	}
	check("JSON", names)

	body, clashHeader, err := NewSubClashService(false, "", false, s).GetClash(client.SubID, host)
	if err != nil {
		t.Fatal(err)
	}
	var clash struct {
		Proxies []struct {
			Name string `yaml:"name"`
		} `yaml:"proxies"`
	}
	if err := yaml.Unmarshal([]byte(body), &clash); err != nil {
		t.Fatal(err)
	}
	names = nil
	for _, proxy := range clash.Proxies {
		names = append(names, proxy.Name)
	}
	check("Clash", names)
	if wantHeader := s.subscriptionUserinfo(traffic); header != wantHeader || clashHeader != wantHeader {
		t.Fatalf("headers JSON %q and Clash %q, want %q", header, clashHeader, wantHeader)
	}
}

func TestSharedInboundUnnamedAndRepeatedHosts(t *testing.T) {
	s, first, client := hostRemarkService("{{EMAIL}}|{DATA_LEFT}")
	first.Id = 1
	second := &model.Inbound{Id: 47, Remark: " "}
	third := &model.Inbound{Id: 8}
	s.statsByEmail = map[string]xray.ClientTraffic{client.Email: first.ClientStats[0]}
	for _, tc := range []struct {
		in   *model.Inbound
		want string
	}{
		{first, "john@example.com|80.00GB"},
		{second, "john@example.com#2|80.00GB"},
		{first, "DE"},
		{second, "john@example.com#2"},
		{third, "john@example.com#3|80.00GB"},
	} {
		if got := s.genHostRemark(tc.in, client, "", ""); got != tc.want {
			t.Errorf("inbound %d = %q, want %q", tc.in.Id, got, tc.want)
		}
	}
}

func TestSharedInboundNamesAreScopedToClient(t *testing.T) {
	s, first, client := hostRemarkService("{{INBOUND}}|{{TRAFFIC_LEFT}}")
	first.Id, first.Remark, client.SubID = 77, "东京", "shared"
	s.statsByEmail = map[string]xray.ClientTraffic{client.Email: first.ClientStats[0], "twin": {}}
	second := &model.Inbound{Id: 23}
	if got := s.genTemplatedRemark(first, client, "", ""); got != "东京|80.00GB" {
		t.Fatal(got)
	}
	twin := model.Client{Email: "twin", SubID: client.SubID}
	if got := s.genTemplatedRemark(second, twin, "", ""); got != "Inbound #23" {
		t.Fatalf("shared sub ID borrowed another client's name: %q", got)
	}
	if got := s.genTemplatedRemark(second, client, "", ""); got != "东京#2|80.00GB" {
		t.Fatal(got)
	}
}
