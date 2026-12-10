package apfs

import (
	"bytes"
	"crypto/sha256"
	"crypto/sha3"
	"testing"

	lru "github.com/hashicorp/golang-lru/v2"
)

func TestSealedChildren(t *testing.T) {
	data := make([]byte, readerBlockSize)
	le.PutUint16(data[32:], nodeNoHeader)
	for _, alg := range []uint32{1, 0x106} {
		cache, _ := lru.New[uint64, *readerBlock](8)
		r := Reader{source: bytes.NewReader(data), size: int64(len(data)), cache: cache, sealed: true, hashType: alg}
		want := sha256.Sum256(data)
		if alg == 0x106 {
			want = sha3.Sum256(data)
		}
		if _, err := r.treeBlock(0, want[:]); err != nil {
			t.Fatal(err)
		}
		want[0] ^= 1
		if _, err := r.treeBlock(0, want[:]); err == nil {
			t.Fatal("accepted damaged child digest")
		}
	}
}
