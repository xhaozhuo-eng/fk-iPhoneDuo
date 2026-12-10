// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"testing"
)

func TestV68GuestRegistry(t *testing.T) {
	old := activeProfile
	defer func() { activeProfile = old }()
	var err error
	activeProfile, err = loadProfile("v68ap-19,4")
	if err != nil {
		t.Fatal(err)
	}
	node := func(name string) *dtNode {
		return &dtNode{props: []dtProp{{name: "name", value: []byte(name)}}}
	}
	product := node("product")
	for _, key := range []string{"exclaves-enabled", "has-exclaves"} {
		product.props = append(product.props, dtProp{name: key, value: u32(1)})
	}
	io := node("arm-io")
	for _, name := range []string{"centauri", "baseband-pcie-leda", "wlan-idc", "wlan-heb", "disp0", "dispsec"} {
		io.children = append(io.children, node(name))
	}
	root := buildRegistry(&dtNode{children: []*dtNode{product, io}})
	tree := root.children[1]
	for _, key := range []string{"exclaves-enabled", "has-exclaves"} {
		prop, _ := tree.children[0].props.get(key)
		v, ok := prop.(vData)
		if !ok || !bytes.Equal(v, u32(0)) {
			t.Fatalf("%s = %v", key, prop)
		}
	}
	kept := tree.children[1].children
	if len(kept) != 2 {
		t.Fatal("unexpected arm-io children")
	}
	for i, name := range []string{"disp0", "dispsec"} {
		if kept[i].name != name || len(kept[i].children) != 1 ||
			kept[i].children[0].name != name || kept[i].children[0].class != "IOMobileFramebufferShim" {
			t.Fatalf("missing framebuffer service on %s", name)
		}
	}
	if kept[0].children[0].id == kept[1].children[0].id {
		t.Fatal("duplicate framebuffer service ID")
	}
}
