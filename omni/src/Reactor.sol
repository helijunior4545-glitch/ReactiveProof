// SPDX-License-Identifier: MIT
pragma solidity ^0.8.29;
interface IOmni {
    struct CallbackConfiguration_V_1_0 { uint256 chainId; address recipient; uint64 gasLimit; bytes payload; }
    function subscribe(uint256,address,uint256,uint256,uint256,uint256) external;
    function requestCallbackV_1_0(CallbackConfiguration_V_1_0 memory) external;
}
contract Reactor {
    struct LogRecord {
        uint256 chain_id; address _contract; uint256 topic_0; uint256 topic_1;
        uint256 topic_2; uint256 topic_3; bytes data; uint256 block_number;
        uint256 op_code; uint256 block_hash; uint256 tx_hash; uint256 log_index;
    }
    address public constant SYSTEM = 0x8888888888888888888888888888888888888888;
    uint256 public constant REACTIVE_IGNORE = 0xa65f96fc951c35ead38878e0f0b7a3c744a6f5ccc1476b313353ce31712313ad;
    uint256 public constant SIGNAL = uint256(keccak256("Signal(address,uint256,uint256)"));
    address public immutable owner;
    address public immutable origin;
    uint256 public immutable originChain;
    uint256 public immutable destinationChain;
    uint256 public immutable threshold;
    address public immutable watchedUser;
    address public recipient;
    mapping(bytes32 => bool) public processed;
    event Activated(address indexed target);
    event Requested(bytes32 indexed id, address indexed user, uint256 value);
    constructor(uint256 source, address sourceContract, uint256 destination, address user, uint256 minimum) payable {
        require(source != 0 && destination != 0 && sourceContract != address(0) && user != address(0));
        owner = msg.sender; originChain = source; origin = sourceContract;
        destinationChain = destination; threshold = minimum; watchedUser = user;
    }
    function activate(address target) external {
        require(msg.sender == owner && recipient == address(0) && target != address(0));
        recipient = target;
        emit Activated(target);
        IOmni(SYSTEM).subscribe(originChain, origin, SIGNAL, uint256(uint160(watchedUser)), REACTIVE_IGNORE, REACTIVE_IGNORE);
    }
    modifier onlySystem { require(msg.sender == SYSTEM, "system only"); _; }
    function react(LogRecord memory log_) external onlySystem {
        require(recipient != address(0));
        if (log_.chain_id != originChain || log_._contract != origin || log_.topic_0 != SIGNAL || log_.op_code != 3 || log_.data.length != 32) return;
        if (log_.topic_1 != uint256(uint160(watchedUser))) return;
        uint256 value = abi.decode(log_.data, (uint256));
        if (value < threshold) return;
        bytes32 id = keccak256(abi.encode(log_.chain_id, log_._contract, log_.tx_hash, log_.log_index));
        if (processed[id]) return;
        processed[id] = true;
        IOmni(SYSTEM).requestCallbackV_1_0(IOmni.CallbackConfiguration_V_1_0({
            chainId: destinationChain, recipient: recipient, gasLimit: 1000000,
            payload: abi.encodeWithSignature("record(address,bytes32,address,uint256)", address(0), id, watchedUser, value)
        }));
        emit Requested(id, watchedUser, value);
    }
    function pay(uint256 amount) external onlySystem {
        (bool ok,) = payable(SYSTEM).call{value:amount}(""); require(ok);
    }
    receive() external payable {}
}
