FROM debian:stable-slim
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server procps iproute2 coreutils curl \
 && mkdir -p /run/sshd /recalbox/share/system /recalbox/share/roms/snes/media /recalbox/share/userscripts \
 && echo 'root:recalboxroot' | chpasswd \
 && sed -i 's/^#*PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config \
 && echo "9.2.3-Pulstar" > /recalbox/recalbox.version \
 && printf 'audio.volume=75\naudio.bgmusic=1\n' > /recalbox/share/system/recalbox.conf \
 && printf 'PNGFAKE' > /recalbox/share/roms/snes/media/smw.png \
 && touch "/recalbox/share/roms/snes/smw.smc" "/recalbox/share/roms/snes/zelda & co.smc" \
 && rm -rf /var/lib/apt/lists/*
COPY es_state.inf /tmp/es_state.inf
COPY gamelist.xml /recalbox/share/roms/snes/gamelist.xml
CMD ["/usr/sbin/sshd","-D","-e"]
