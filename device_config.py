import random
from ipaddress import IPv4Network

from models import Node, Topology


def generate_configuration(seed):
    rng = random.Random(seed)
    base = '10.0' if seed == 0 else f'10.{rng.randint(1, 254)}'
    prefixes = [24] * 4 if seed == 0 else rng.sample(range(24, 28), 4)
    lans = [IPv4Network(f'{base}.{octet}.0/{prefix}')
            for octet, prefix in zip((0, 1, 3, 4), prefixes)]
    transit = IPv4Network(f'{base}.2.0/30')
    interfaces = ('eth0', 'eth1', 'eth2')

    nodes = [
        Node('PC1', 'PC', '', 80, 105),
        Node('F1', 'Router', '', 350, 105),
        Node('F2', 'Router', '', 650, 105),
        Node('PC2', 'PC', '', 920, 105),
        Node('PC3', 'PC', '', 165, 305),
        Node('PC4', 'PC', '', 835, 305),
    ]
    def link(a, b, ia, ib, network):
        return dict(a=a, b=b, ia=ia, ib=ib, network=str(network),
                    netmask=str(network.netmask), broadcast=str(network.broadcast_address))

    edges = [
        link('PC1', 'F1', '', 'eth1', lans[0]),
        link('F1', 'F2', 'eth0', 'eth0', transit),
        link('F2', 'PC2', 'eth1', '', lans[1]),
        link('F1', 'PC3', 'eth2', '', lans[2]),
        link('F2', 'PC4', 'eth2', '', lans[3]),
    ]
    rows = []

    def add_row(device, key, section, title, fields, solution, *, layout=None):
        row = dict(id=f'{device}-{key}', device=device, section=section,
                   title=title, solution=solution, fields=fields)
        if layout:
            row['layout'] = layout
        rows.append(row)

    def text_field(label, answer, hint):
        return dict(type='text', label=label, answer=str(answer), hint=hint)

    def select_field(label, answer, options, hint):
        rng.shuffle(options)
        return dict(type='select', label=label, answer=answer, options=options, hint=hint)

    def address_fields(network, address, ip_hint, *, linux=False):
        labels = ('network', 'netmask', 'address', 'broadcast') if linux else ('NETWORK', 'MASK', 'IP', 'BROADCAST')
        return [
            text_field(labels[0], network.network_address, 'Usa l’indirizzo di rete del collegamento.'),
            text_field(labels[1], network.netmask, 'Converti il prefisso CIDR in una maschera decimale puntata.'),
            text_field(labels[2], address, ip_hint),
            text_field(labels[3], network.broadcast_address, 'Usa l’ultimo indirizzo della sottorete.'),
        ]

    for index, network in enumerate(lans):
        pc = f'PC{index + 1}'
        router = f'F{index % 2 + 1}'
        interface = f'eth{index // 2 + 1}'
        gateway, ip = network[1], network[2]
        fields = address_fields(network, ip, 'Assegna al PC il secondo indirizzo utilizzabile della LAN.')
        fields.append(text_field('GW', gateway, f'Usa l’indirizzo di {router} {interface}, sulla stessa LAN del PC.'))
        add_row(pc, 'lan', 'Configurazione VPCS', 'Indirizzamento del PC', fields,
                f'ip {ip} {network.netmask} {gateway}')

    for index, router in enumerate(('F1', 'F2')):
        peer = 'F2' if router == 'F1' else 'F1'
        for interface, network, address in [
            ('eth0', transit, transit[index + 1]),
            ('eth1', lans[index], lans[index][1]),
            ('eth2', lans[index + 2], lans[index + 2][1]),
        ]:
            auto_line = f'auto {interface}'
            iface_line = f'iface {interface} inet static'
            fields = [
                select_field('Avvio automatico', auto_line, [f'auto {name}' for name in interfaces],
                             f'Seleziona l’avvio automatico di {interface}.'),
                select_field('Configurazione IPv4', iface_line,
                             [f'iface {name} inet static' for name in interfaces] + [f'iface {interface} inet dhcp'],
                             f'Seleziona la configurazione IPv4 statica di {interface}.'),
            ]
            hint = ('Segui l’ordine degli IP sul transito indicato nella consegna.' if interface == 'eth0'
                    else 'Assegna a questa interfaccia il primo indirizzo utilizzabile della LAN.')
            fields.extend(address_fields(network, address, hint, linux=True))
            add_row(router, interface, 'Indirizzamento delle interfacce', interface, fields,
                    f'{auto_line}\n{iface_line}\n'
                    f'    network {network.network_address}\n    netmask {network.netmask}\n'
                    f'    address {address}\n    broadcast {network.broadcast_address}',
                    layout='interface')

        next_hop = transit[2 - index]
        for remote_interface, remote in [('eth1', lans[1 - index]), ('eth2', lans[3 - index])]:
            key = 'route' if remote_interface == 'eth1' else 'route-eth2'
            add_row(router, key, 'Routing verso le LAN remote', f'Raggiungi la LAN di {peer} {remote_interface}', [
                text_field('Destinazione CIDR', remote, 'Inserisci rete e prefisso della LAN remota in formato CIDR.'),
                text_field('Next hop', next_hop, f'Usa l’indirizzo di {peer} eth0 sul transito.'),
                text_field('Interfaccia di uscita', 'eth0', 'Indica la porta locale collegata all’altro router.'),
            ], f'post-up route add -net {remote} gw {next_hop} dev eth0')

    topology = Topology(nodes, edges, {}, rows, [])
    topology.details = dict(width=1000, height=360, targets=[])
    return topology
