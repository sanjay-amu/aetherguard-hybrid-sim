// Optional ns-3 topology sketch for reproducing the paper's network model.
//
// This file is intentionally kept as a mapping reference because ns-3 is not
// bundled with the local workspace. Use the Python simulator in src/ as the
// runnable source of record unless you install ns-3 separately.

#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"

using namespace ns3;

int
main(int argc, char* argv[])
{
  double dataRateGbps = 100.0;
  double fpgaDelayNs = 43.75;
  double dmaDelayUs = 1.20;

  CommandLine cmd(__FILE__);
  cmd.AddValue("dataRateGbps", "Modeled line rate in Gbps", dataRateGbps);
  cmd.AddValue("fpgaDelayNs", "FPGA HIT latency in nanoseconds", fpgaDelayNs);
  cmd.AddValue("dmaDelayUs", "P2P/DMA transfer delay in microseconds", dmaDelayUs);
  cmd.Parse(argc, argv);

  NodeContainer nodes;
  nodes.Create(2);

  PointToPointHelper p2p;
  p2p.SetDeviceAttribute("DataRate", StringValue(std::to_string(dataRateGbps) + "Gbps"));
  p2p.SetChannelAttribute("Delay", TimeValue(NanoSeconds(fpgaDelayNs)));

  NetDeviceContainer devices = p2p.Install(nodes);

  InternetStackHelper stack;
  stack.Install(nodes);

  Ipv4AddressHelper address;
  address.SetBase("10.1.1.0", "255.255.255.0");
  Ipv4InterfaceContainer interfaces = address.Assign(devices);

  // A full ns-3 implementation should add:
  // 1. An OnOffApplication or custom packet generator sized for 512-byte messages.
  // 2. A queueing discipline or application-level delay model for GPU escalation.
  // 3. FlowMonitor collection for throughput and delay percentiles.
  // 4. A software-baseline run with a higher channel/application processing delay.
  //
  // The Python simulator already implements these queueing semantics directly.
  Simulator::Stop(Seconds(1.0));
  Simulator::Run();
  Simulator::Destroy();

  return 0;
}

