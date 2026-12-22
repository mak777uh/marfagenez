namespace MarfagenezFixture

def HasReserve (reserve required : Nat) : Prop :=
  required <= reserve

theorem reserve_sufficient {reserve required : Nat}
    (h : required <= reserve) :
    HasReserve reserve required := h

end MarfagenezFixture
