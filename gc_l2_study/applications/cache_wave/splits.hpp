#pragma once
// Row partitions fixed before the comparison. A-H are the earlier inputs.
// I-P are kept apart for validation on new partitions of the same tensors.
inline const std::map<std::string,Rows>& validation_splits(){
    static const std::map<std::string,Rows> inputs={
        {"i",{136,120}}, {"j",{176,80}}, {"k",{200,56}}, {"l",{152,72,32}},
        {"m",{96,88,72}}, {"n",{88,72,56,40}}, {"o",{80,64,48,40,24}},
        {"p",{120,56,40,24,16}}
    };
    return inputs;
}
